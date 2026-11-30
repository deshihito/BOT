"""CLI entry point for AGO CODE HARNESS."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agent import AgentRunner
from .config import load_config, save_config
from .deepai import DeepAIClient, DeepAIError


def _cmd_models(args) -> int:
    client = DeepAIClient()
    try:
        free = client.free_models()
    except DeepAIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for m in free:
        print(f"{m.get('id')}\t{m.get('name')}")
    print(f"({len(free)} free models; premier models are excluded by design)")
    return 0


def _cmd_run(args) -> int:
    cfg, _ = load_config(args.config)
    profile = cfg.profile(args.profile) if args.profile else cfg.main
    if profile is None:
        print(f"error: profile not found: {args.profile}", file=sys.stderr)
        return 2
    if args.model:
        profile.model = args.model
    if args.max_steps:
        profile.max_steps = args.max_steps
    session_id = args.session
    if args.resume and not session_id:
        sdir = Path(args.dir).resolve() / ".ago-harness" / "sessions"
        files = sorted(sdir.glob("*.json"), key=lambda p: p.stat().st_mtime) \
            if sdir.exists() else []
        if files:
            session_id = files[-1].stem
    if args.resume and session_id:
        print(f"resuming session {session_id}")
    runner = AgentRunner(cfg, args.dir)
    try:
        result = runner.run(args.task, profile, mode=args.mode,
                            session_id=session_id, resume=args.resume,
                            create_branch=not args.no_branch)
    except DeepAIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("\n=== RESULT ===")
    print(f"status: {result['status']}  steps: {result['steps']}  seconds: {result['seconds']}")
    print(f"tokens: {result['usage']}")
    print(f"artifacts: {result['run_dir']}")
    if result["diff_stat"]:
        print(f"diff stat:\n{result['diff_stat']}")
    print("\n" + result["final_text"])
    return 0 if result["status"] == "completed" else 3


def _cmd_sessions(args) -> int:
    sdir = Path(args.dir).resolve() / ".ago-harness" / "sessions"
    if not sdir.exists():
        print("no sessions yet")
        return 0
    for f in sorted(sdir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        print(f"{d['id']}  {d.get('updated', '')}  [{d.get('status')}]  "
              f"{d.get('profile')}/{d.get('model')}  {str(d.get('task'))[:70]}")
    return 0


def _cmd_config(args) -> int:
    cfg, path = load_config(args.config)
    if args.config_cmd == "init":
        save_config(cfg, args.config)
        print(f"wrote default config to {path}")
    else:
        print(f"# {path}")
        print(json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2))
    return 0


def _cmd_ui(args) -> int:
    from .ui import serve
    cfg, path = load_config(args.config)
    serve(cfg, path, Path(args.dir).resolve(), args.port)
    return 0


def _cmd_web(args) -> int:
    from .web.app import serve
    serve(args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ago-harness", description="AGO CODE HARNESS")
    parser.add_argument("--config", help="config file path (default: ./ago-harness.config.json)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="run a coding task")
    p_run.add_argument("--config", dest="config_sub")
    p_run.add_argument("task")
    p_run.add_argument("--dir", default=".", help="project directory")
    p_run.add_argument("--profile", help="agent profile name (default: main)")
    p_run.add_argument("--model", help="override the profile model (free models only)")
    p_run.add_argument("--mode", default="accept-edits",
                       choices=["plan", "accept-edits", "auto"])
    p_run.add_argument("--max-steps", type=int)
    p_run.add_argument("--no-branch", action="store_true", help="do not create a harness branch")
    p_run.add_argument("--session", help="session id to continue (with --resume)")
    p_run.add_argument("--resume", action="store_true",
                       help="carry the session's earlier turns into this run")
    p_run.set_defaults(func=_cmd_run)

    p_models = sub.add_parser("models", help="list free (unmetered) models")
    p_models.set_defaults(func=_cmd_models)

    p_sessions = sub.add_parser("sessions", help="list sessions for a project")
    p_sessions.add_argument("--config", dest="config_sub")
    p_sessions.add_argument("--dir", default=".")
    p_sessions.set_defaults(func=_cmd_sessions)

    p_config = sub.add_parser("config", help="show or initialise the config")
    p_config.add_argument("--config", dest="config_sub")
    p_config.add_argument("config_cmd", choices=["show", "init"])
    p_config.set_defaults(func=_cmd_config)

    p_ui = sub.add_parser("ui", help="start the configuration Web UI")
    p_ui.add_argument("--config", dest="config_sub")
    p_ui.add_argument("--dir", default=".", help="project directory")
    p_ui.add_argument("--port", type=int, default=8765)
    p_ui.set_defaults(func=_cmd_ui)

    p_web = sub.add_parser("web", help="start the AGO CODE HARNESS Web service")
    p_web.add_argument("--port", type=int, default=8765)
    p_web.set_defaults(func=_cmd_web)

    args = parser.parse_args(argv)
    if getattr(args, "config_sub", None):
        args.config = args.config_sub
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
