"""AGO Coder用のBot側実行サービス。

AI プロバイダを直接は呼ばず、同一ホスト上の AGO CODE ハーネス
（code-harness/ago_harness.py）を plan モードでサブプロセス実行し、
リポジトリを実際に読み取り調査した結果を回答として返す。plan モード
ではファイル編集は行われない。
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
HARNESS_ENTRY = REPO_ROOT / "code-harness" / "ago_harness.py"

TASK_PREAMBLE = (
    "あなたはAGO Coderです。次の質問に、日本語で簡潔に回答してください。"
    "このリポジトリを実際に読み取り調査した内容に基づいて答えてください。"
    "plan モードのため、ファイルの編集は行わず、調査結果と回答だけを"
    "最終テキストとして出力してください。\n\n質問: "
)

# 同時実行は Pi の負荷保護のため最大1つ。
_run_semaphore = asyncio.Semaphore(1)


@dataclass(frozen=True)
class CoderReply:
    text: str
    provider: str
    model: str


def _timeout_seconds() -> float:
    try:
        return float(os.getenv("AGO_CODER_TIMEOUT", "240"))
    except ValueError:
        return 240.0


def _profile_name() -> str:
    return os.getenv("AGO_CODER_PROFILE", "main").strip() or "main"


def _extract_result(stdout: str) -> tuple[str, str]:
    """CLI 出力から (status, final_text) を取り出す。

    構造化成果物（run_dir の implementation_plan.md / walkthrough.md）が
    読めればそちらを優先し、無理なら stdout の `=== RESULT ===` 以降を
    パースする。
    """
    marker = "=== RESULT ==="
    index = stdout.find(marker)
    section = stdout[index + len(marker):] if index >= 0 else stdout
    status = ""
    run_dir = ""
    body_lines: list[str] = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("status:"):
            status = stripped.split(":", 1)[1].split()[0] if ":" in stripped else ""
            continue
        if stripped.startswith("tokens:") or stripped.startswith("diff stat:"):
            continue
        if stripped.startswith("artifacts:"):
            run_dir = stripped.split(":", 1)[1].strip()
            continue
        body_lines.append(line)
    if run_dir:
        for name in ("implementation_plan.md", "walkthrough.md"):
            path = Path(run_dir) / name
            try:
                text = path.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if not text:
                continue
            if name == "walkthrough.md":
                match = re.search(r"## Result\s*\n(.*?)(?:\n## |\Z)", text, re.DOTALL)
                if match:
                    text = match.group(1).strip()
            if text:
                return status, text
    return status, "\n".join(body_lines).strip()


async def _run_harness(task: str, profile: str, timeout: float) -> str:
    """ハーネス CLI を実行し、final_text を返す。失敗は RuntimeError。"""
    command = [
        sys.executable, str(HARNESS_ENTRY), "run", task,
        "--dir", str(REPO_ROOT),
        "--mode", "plan",
        "--profile", profile,
        "--no-branch",
    ]
    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            process.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        raise RuntimeError("AGO CODE harness timed out") from None
    stdout = stdout_bytes.decode("utf-8", errors="replace")
    status, final_text = _extract_result(stdout)
    if process.returncode != 0 or status != "completed":
        detail = (stderr_bytes.decode("utf-8", errors="replace").strip()
                  or final_text or f"exit code {process.returncode}")
        logger.warning(
            "AGO Coder harness failed: status=%s returncode=%s detail=%s",
            status or "-", process.returncode, detail[:300],
        )
        raise RuntimeError("AGO CODE harness did not complete")
    if not final_text:
        raise RuntimeError("AGO CODE harness returned an empty reply")
    return final_text


async def reply(prompt: str, user_id: int) -> CoderReply:
    prompt = prompt.strip()
    if not prompt or len(prompt) > 4000:
        raise ValueError("prompt is invalid")

    profile = _profile_name()
    task = TASK_PREAMBLE + prompt
    async with _run_semaphore:
        text = await _run_harness(task, profile, _timeout_seconds())
    return CoderReply(text=text, provider="ago-code", model=profile)
