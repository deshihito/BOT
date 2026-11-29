"""Deterministic project map, computed by the harness before a run.

Measured failure (2026-11-30): on an open-ended "review this repo" task
the model spent most of its step budget and context re-deriving basic
facts — the file tree, which files are big, where the entry points are,
how tests run — and reached the step limit with zero findings. Those
facts are deterministic, so the harness measures them itself (zero
model steps) and injects the map into the system prompt. The model's
budget is then spent reading code, not surveying.

The map is bounded and never raises: on any failure it returns "".
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from .tools import SKIP_DIRS, is_denied

MAX_MAP_CHARS = 6_000
_MAX_COUNT_BYTES = 2_000_000  # files larger than this are sized, not line-counted


def _git_files(root: Path) -> list[str] | None:
    try:
        proc = subprocess.run(["git", "-C", str(root), "ls-files"],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return [line for line in proc.stdout.splitlines() if line.strip()]


def _walk_files(root: Path) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            out.append(str((Path(dirpath) / name).relative_to(root)))
    return out


def _child_repos(root: Path) -> list[Path]:
    try:
        return sorted(p for p in root.iterdir()
                      if p.is_dir() and (p / ".git").exists())
    except OSError:
        return []


def _count_lines(path: Path) -> int | None:
    """Line count for text files; None for binary or oversized files."""
    try:
        if path.stat().st_size > _MAX_COUNT_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def _repo_map(root: Path, prefix: str = "") -> str:
    files = _git_files(root)
    if files is None:
        files = _walk_files(root)
    files = [f for f in files if not is_denied(Path(f))
             and not f.startswith(".ago-harness/")]
    lines_by_file: dict[str, int] = {}
    binary = 0
    for rel in files:
        n = _count_lines(root / rel)
        if n is None:
            binary += 1
        else:
            lines_by_file[rel] = n
    total_lines = sum(lines_by_file.values())

    out = [f"{prefix}files: {len(files)} ({len(lines_by_file)} text, {binary} binary/other), "
           f"total lines: {total_lines}"]

    # directory rollup: files and lines per top-level directory
    dirs: dict[str, list[int]] = {}
    for rel in files:
        top = rel.split("/")[0] if "/" in rel else "(root)"
        d = dirs.setdefault(top, [0, 0])
        d[0] += 1
        d[1] += lines_by_file.get(rel, 0)
    if dirs:
        out.append("by directory (files / lines):")
        for name, (fc, lc) in sorted(dirs.items(), key=lambda kv: -kv[1][1])[:12]:
            out.append(f"  {name}: {fc} / {lc}")

    largest = sorted(lines_by_file.items(), key=lambda kv: -kv[1])[:12]
    if largest:
        out.append("largest files (lines):")
        for rel, n in largest:
            out.append(f"  {n:>7}  {rel}")

    detected = _detect_commands(root, set(files))
    if detected:
        out.append("detected commands / entry points:")
        out.extend(f"  {d}" for d in detected)
    return "\n".join(out)


def _detect_commands(root: Path, files: set[str]) -> list[str]:
    found = []
    if "package.json" in files:
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
            scripts = pkg.get("scripts") or {}
            for key in ("test", "build", "lint", "typecheck", "dev", "start"):
                if key in scripts:
                    found.append(f"npm run {key}: {str(scripts[key])[:80]}")
            if pkg.get("main"):
                found.append(f"package.json main: {pkg['main']}")
        except (OSError, ValueError):
            pass
    for marker, note in (("pyproject.toml", "python project (pyproject.toml)"),
                         ("pytest.ini", "pytest configured (pytest.ini)"),
                         ("setup.cfg", "python project (setup.cfg)"),
                         ("Cargo.toml", "rust project (Cargo.toml)"),
                         ("go.mod", "go project (go.mod)"),
                         ("Makefile", "Makefile present")):
        if marker in files:
            found.append(note)
    if any(f.startswith("tests/") or f.startswith("test/") for f in files):
        found.append("tests directory present")
    for readme in ("README.md", "README.rst", "README.txt", "README"):
        if readme in files:
            try:
                for line in (root / readme).read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.strip():
                        found.append(f"README: {line.strip()[:100]}")
                        break
            except OSError:
                pass
            break
    return found


def build_project_map(root: str | Path, max_chars: int = MAX_MAP_CHARS) -> str:
    """Project map text for the system prompt; "" when nothing is known."""
    try:
        root = Path(root).resolve()
        if not root.is_dir():
            return ""
        children = [] if _git_files(root) is not None else _child_repos(root)
        if children:
            parts = [f"multi-repo project: {len(children)} repositories"]
            for sub in children:
                parts.append(f"== {sub.name} ==")
                parts.append(_repo_map(sub))
            text = "\n".join(parts)
        else:
            text = _repo_map(root)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n... [project map truncated by the harness]"
        return text
    except Exception:
        return ""
