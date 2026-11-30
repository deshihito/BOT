"""Worker entry point: runs one job in a separate process.

The worker's environment contains no DeepAI key, no GitHub token and no
Discord secret. Model calls go through the gateway (per-run token);
all file/command tools run inside the job workspace under the harness
guard.

Usage: python -m harness.web.worker <spec.json>
Spec: {task, profile_name, mode, workspace, config, gateway_url,
       gateway_token, log_path, result_path}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from harness.agent import AgentRunner
from harness.config import HarnessConfig
from harness.deepai import GatewayClient


def main(spec_path: str) -> int:
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    log_path = Path(spec["log_path"])
    result_path = Path(spec["result_path"])
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def _log(line: str) -> None:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(str(line) + "\n")

    try:
        cfg = HarnessConfig.from_dict(spec.get("config") or {})
        profile = cfg.profile(spec.get("profile_name") or "main") or cfg.main
        client = GatewayClient(spec["gateway_url"], spec["gateway_token"])
        factory = lambda: GatewayClient(spec["gateway_url"], spec["gateway_token"])  # noqa: E731
        runner = AgentRunner(cfg, spec["workspace"], client=client, log=_log,
                             client_factory=factory,
                             state_dir=spec.get("state_dir"))
        result = runner.run(spec["task"], profile, mode=spec.get("mode", "accept-edits"),
                            session_id=spec.get("session_id"),
                            resume=bool(spec.get("resume")), create_branch=False)
        result_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return 0 if result.get("status") == "completed" else 3
    except Exception as exc:
        _log(f"worker failed: {type(exc).__name__}: {exc}")
        result_path.write_text(json.dumps(
            {"status": "failed", "error": f"{type(exc).__name__}: {exc}"},
            ensure_ascii=False), encoding="utf-8")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
