import asyncio
from unittest.mock import AsyncMock, patch

from core.general.ai import coder_service


def test_coder_runs_harness_in_plan_mode_and_returns_reply():
    with patch(
        "core.general.ai.coder_service._run_harness",
        new=AsyncMock(return_value="調査結果の回答"),
    ) as run:
        result = asyncio.run(coder_service.reply("コードを見て", 123))

    assert result == coder_service.CoderReply(
        text="調査結果の回答", provider="ago-code", model="main"
    )
    task = run.await_args.args[0]
    assert "コードを見て" in task
    assert "AGO Coder" in task
    assert run.await_args.args[1] == "main"


def test_coder_profile_comes_from_env():
    with patch.dict("os.environ", {"AGO_CODER_PROFILE": "reviewer"}), patch(
        "core.general.ai.coder_service._run_harness",
        new=AsyncMock(return_value="回答"),
    ) as run:
        result = asyncio.run(coder_service.reply("設計を説明して", 456))

    assert result.model == "reviewer"
    assert run.await_args.args[1] == "reviewer"


def test_coder_propagates_harness_failure_as_runtime_error():
    with patch(
        "core.general.ai.coder_service._run_harness",
        new=AsyncMock(side_effect=RuntimeError("AGO CODE harness did not complete")),
    ):
        try:
            asyncio.run(coder_service.reply("質問", 123))
        except RuntimeError:
            pass
        else:
            raise AssertionError("harness failure was not propagated")


def test_coder_rejects_empty_prompt():
    try:
        asyncio.run(coder_service.reply("  ", 123))
    except ValueError:
        pass
    else:
        raise AssertionError("empty prompt was accepted")


def test_extract_result_prefers_plan_artifact(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "implementation_plan.md").write_text("成果物の本文", encoding="utf-8")
    stdout = (
        "noise\n=== RESULT ===\n"
        "status: completed  steps: 3  seconds: 1.0\n"
        "tokens: {}\n"
        f"artifacts: {run_dir}\n"
        "\nstdout側の本文"
    )
    status, text = coder_service._extract_result(stdout)
    assert status == "completed"
    assert text == "成果物の本文"


def test_extract_result_falls_back_to_stdout():
    stdout = (
        "=== RESULT ===\n"
        "status: max_steps  steps: 40  seconds: 9.9\n"
        "tokens: {}\n"
        "artifacts: /nonexistent/run\n"
        "\n途中までのまとめ"
    )
    status, text = coder_service._extract_result(stdout)
    assert status == "max_steps"
    assert text == "途中までのまとめ"


def test_extract_result_reads_walkthrough_result_section(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "walkthrough.md").write_text(
        "# Walkthrough\n\n## Result\n\n歩行結果の本文\n\n## Diff stat\n\n```\n(none)\n```\n",
        encoding="utf-8",
    )
    stdout = f"=== RESULT ===\nstatus: completed\nartifacts: {run_dir}\n"
    status, text = coder_service._extract_result(stdout)
    assert status == "completed"
    assert text == "歩行結果の本文"
