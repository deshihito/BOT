"""Git publishing backends for the push_changes / create_pull_request tools.

The agent holds PR authority (user decision 2026-11-30: a harness with
strong restrictions is one nobody uses). HOW the authority is exercised
depends on the deployment:

- CLI: LocalGitBackend — the user's own git/gh credentials on their
  machine, exactly like the user running the commands themselves.
- Web: GatewayGitBackend — the worker asks the Web app server, which
  holds the user's GitHub OAuth token and performs the push / PR call.
  The token never enters the worker process or the model's environment.

Both return result strings for the model ("OK: ..." / "ERROR: ...").
"""
from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

GIT_IDENTITY = ["-c", "user.email=harness@agobot.app",
                "-c", "user.name=AGO CODE HARNESS"]
DEFAULT_MESSAGE = "AGO CODE HARNESS changes"


def _git(d: Path, *args: str, timeout: int = 120) -> tuple[int, str]:
    try:
        proc = subprocess.run(["git", "-C", str(d), *args],
                              capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except FileNotFoundError:
        return 127, "git not found"
    except subprocess.TimeoutExpired:
        return 124, "git command timed out"


def _is_repo(d: Path) -> bool:
    code, _ = _git(d, "rev-parse", "--git-dir", timeout=15)
    return code == 0


def _resolve_repo(root: Path, repo: str | None) -> Path | str:
    """Pick the repo directory to publish: the explicit repo subdir, the
    root itself, or the single repo inside a multi-repo container.
    In a single-repo project the repo argument can only mean that one
    repository (models pass the GitHub repo name, not the directory),
    so it is accepted as a label there."""
    if repo:
        if _is_repo(root):
            return root
        d = (root / repo).resolve()
        if root != d and root not in d.parents:
            return "ERROR: repo escapes the project root"
        if not _is_repo(d):
            return f"ERROR: {repo} is not a git repository"
        return d
    if _is_repo(root):
        return root
    repos = [p for p in sorted(root.iterdir())
             if p.is_dir() and p.name != ".ago-harness" and _is_repo(p)]
    if len(repos) == 1:
        return repos[0]
    if not repos:
        return "ERROR: no git repository found in this project"
    names = ", ".join(p.name for p in repos)
    return f"ERROR: several repositories ({names}); pass repo=<name>"


def _current_branch(d: Path) -> str:
    code, out = _git(d, "branch", "--show-current", timeout=15)
    return out.strip() if code == 0 else ""


class LocalGitBackend:
    """Publish with the ambient git/gh credentials (CLI deployment)."""

    def push(self, root: Path, message: str | None = None,
             repo: str | None = None) -> str:
        d = _resolve_repo(Path(root), repo)
        if isinstance(d, str):
            return d
        branch = _current_branch(d)
        if not branch:
            return "ERROR: not on a branch (detached HEAD); nothing to push"
        code, status = _git(d, "status", "--porcelain")
        dirty = [ln for ln in status.splitlines()
                 if ln.strip() and ".ago-harness" not in ln]
        committed = ""
        if dirty:
            _git(d, "add", "-A", "--", ".", ":(exclude).ago-harness")
            code, out = _git(d, *GIT_IDENTITY, "commit", "-q", "-m",
                             message or DEFAULT_MESSAGE)
            if code != 0:
                return f"ERROR: commit failed: {out[:300]}"
            committed = " (committed pending changes first)"
        code, out = _git(d, "push", "origin", f"HEAD:refs/heads/{branch}")
        if code != 0:
            return f"ERROR: push failed: {out[:300]}"
        return f"OK: pushed branch {branch} to origin{committed}"

    def pull_request(self, root: Path, title: str | None = None,
                     body: str | None = None, repo: str | None = None) -> str:
        d = _resolve_repo(Path(root), repo)
        if isinstance(d, str):
            return d
        pushed = self.push(root, repo=repo)
        if pushed.startswith("ERROR"):
            return pushed
        branch = _current_branch(d)
        if not title:
            _, subject = _git(d, "log", "-1", "--pretty=%s", timeout=15)
            title = subject.strip() or DEFAULT_MESSAGE
        try:
            proc = subprocess.run(
                ["gh", "pr", "create", "--title", title,
                 "--body", body or "— AGO CODE HARNESS",
                 "--head", branch],
                cwd=str(d), capture_output=True, text=True, timeout=120)
        except FileNotFoundError:
            return "ERROR: gh CLI not found; cannot create the pull request"
        except subprocess.TimeoutExpired:
            return "ERROR: gh pr create timed out"
        out = (proc.stdout + proc.stderr).strip()
        if proc.returncode != 0:
            return f"ERROR: gh pr create failed: {out[:300]}"
        url = next((ln.strip() for ln in out.splitlines()
                    if ln.strip().startswith("http")), "")
        return f"OK: pull request created: {url or out[:200]}"


class GatewayGitBackend:
    """Publish through the Web app server (Web deployment).

    The server holds the user's GitHub token, applies the gate
    guardrails (secret scan, .github/workflows refusal) and performs
    the push / PR creation for the job this run token belongs to."""

    def __init__(self, base_url: str, token: str, timeout: float = 180.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _post(self, path: str, payload: dict) -> tuple[int, dict]:
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.token}"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                return exc.code, json.loads(raw or "{}")
            except json.JSONDecodeError:
                return exc.code, {"error": raw[:300]}
        except Exception as exc:
            return 0, {"error": f"git gateway unreachable: {type(exc).__name__}: {exc}"}

    def push(self, root: Path, message: str | None = None,
             repo: str | None = None) -> str:
        code, body = self._post("/internal/git/push",
                                {"message": message, "repo": repo})
        if code != 200:
            return f"ERROR: {body.get('error') or f'push failed (HTTP {code})'}"
        return f"OK: pushed branch {body.get('branch')} ({', '.join(body.get('pushed') or [])})"

    def pull_request(self, root: Path, title: str | None = None,
                     body: str | None = None, repo: str | None = None) -> str:
        code, resp = self._post("/internal/git/pull-request",
                                {"title": title, "body": body, "repo": repo})
        if code != 200:
            return f"ERROR: {resp.get('error') or f'PR creation failed (HTTP {code})'}"
        urls = resp.get("pr_urls") or []
        return "OK: pull request created: " + (", ".join(urls) or "(no url returned)")
