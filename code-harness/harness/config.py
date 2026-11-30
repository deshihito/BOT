"""Configuration for AGO CODE HARNESS.

One JSON file (default: ./ago-harness.config.json, overridable with
AGO_HARNESS_CONFIG or --config) shared by the CLI and the Web UI.
Agents and subagents are configured as profiles: model, limits, allowed
tools and an extra system prompt.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

ALL_TOOLS = ["list_files", "read_file", "write_file", "edit_file", "search_code",
             "run_command", "web_search", "web_fetch",
             "push_changes", "create_pull_request"]
READONLY_TOOLS = ["list_files", "read_file", "search_code", "web_search", "web_fetch"]


REVIEW_PROTOCOL = """Structured review protocol:
- The harness already measured the project map (file tree, sizes, entry points, test commands) — it is in the system prompt. Trust it. Do NOT spend steps re-listing the project; orientation is at most 1/3 of your step budget.
- Then pick the highest-risk code — entry points, the largest files, state and data handling, anything touching money, auth or external input — and READ it properly, in ranges. Skimming everything shallowly is a failed review.
- Your final message is findings only, in this shape:
  1. Findings, most severe first. Each one: [critical|major|minor] path:line — what is wrong, the evidence you actually read, and the impact.
  2. "Checked, no issues found": the areas you genuinely read and cleared.
  3. "Not checked": everything you did not reach. Say so plainly.
- Never narrate process ("I looked at X") without a finding attached. Never report step counts or your own tool usage. Never state facts about a file you did not actually read.
- If you run out of steps, the same format applies to what you have: partial findings beat a tour of the project."""

_OLD_REVIEWER_EXTRA = ("Review only. Do not edit files. "
                       "Point out defects with file and line references.")
REVIEWER_EXTRA = "Review only. Do not edit files.\n" + REVIEW_PROTOCOL


@dataclass
class AgentProfile:
    name: str = "main"
    role: str = "main"
    model: str = "glm-5.3-flash"
    enabled: bool = True
    max_steps: int = 40
    tools: list[str] = field(default_factory=lambda: list(ALL_TOOLS))
    system_prompt_extra: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "AgentProfile":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class GlobalSettings:
    parallelism: int = 3
    web_search_enabled: bool = True
    same_error_limit: int = 3
    bad_tool_call_limit: int = 2
    command_timeout: int = 120


@dataclass
class HarnessConfig:
    main: AgentProfile = field(default_factory=lambda: AgentProfile(
        name="main", role="main", model="glm-5.3-flash", max_steps=40))
    subagents: list[AgentProfile] = field(default_factory=list)
    settings: GlobalSettings = field(default_factory=GlobalSettings)

    @classmethod
    def defaults(cls) -> "HarnessConfig":
        cfg = cls()
        cfg.subagents = [
            AgentProfile(name="researcher", role="research / investigation",
                         model="mimo-2.6-flash", max_steps=15,
                         tools=list(READONLY_TOOLS),
                         system_prompt_extra="Investigate only. Do not edit files. "
                                             "Report concrete findings with file paths."),
            AgentProfile(name="implementer", role="implementation",
                         model="glm-5.3-flash", max_steps=40,
                         tools=list(ALL_TOOLS)),
            AgentProfile(name="reviewer", role="diff review and test verification",
                         model="qwen-3.8-flash", max_steps=30,
                         tools=["list_files", "read_file", "search_code", "run_command"],
                         system_prompt_extra=REVIEWER_EXTRA),
        ]
        return cfg

    @classmethod
    def from_dict(cls, d: dict) -> "HarnessConfig":
        cfg = cls.defaults()
        if "main" in d:
            cfg.main = AgentProfile.from_dict(d["main"])
        if "subagents" in d:
            cfg.subagents = [AgentProfile.from_dict(s) for s in d["subagents"]]
        if "settings" in d:
            known = {f for f in GlobalSettings.__dataclass_fields__}
            cfg.settings = GlobalSettings(**{k: v for k, v in d["settings"].items() if k in known})
        # Compat migration: profiles saved before list_files existed get it
        # added — it is read-only and every profile needs a way to see the
        # project structure (measured failure without it, 2026-11-30).
        for prof in [cfg.main, *cfg.subagents]:
            if "list_files" not in prof.tools:
                prof.tools = ["list_files", *prof.tools]
        # Compat migration: a reviewer still carrying the pre-2026-11-30
        # one-line prompt (i.e. the untouched old default) is upgraded to
        # the structured review protocol. Customized prompts are kept.
        for prof in cfg.subagents:
            if prof.name == "reviewer" and prof.system_prompt_extra == _OLD_REVIEWER_EXTRA:
                prof.system_prompt_extra = REVIEWER_EXTRA
        return cfg

    def to_dict(self) -> dict:
        return {"main": asdict(self.main),
                "subagents": [asdict(s) for s in self.subagents],
                "settings": asdict(self.settings)}

    def profile(self, name: str) -> AgentProfile | None:
        if name == self.main.name:
            return self.main
        for s in self.subagents:
            if s.name == name:
                return s
        return None


def config_path(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit)
    env = os.environ.get("AGO_HARNESS_CONFIG")
    if env:
        return Path(env)
    return Path.cwd() / "ago-harness.config.json"


def load_config(explicit: str | None = None) -> tuple[HarnessConfig, Path]:
    path = config_path(explicit)
    if path.exists():
        try:
            return HarnessConfig.from_dict(json.loads(path.read_text(encoding="utf-8"))), path
        except (json.JSONDecodeError, TypeError, ValueError):
            pass  # fall through to defaults; never crash on a broken config
    return HarnessConfig.defaults(), path


def save_config(cfg: HarnessConfig, explicit: str | None = None) -> Path:
    path = config_path(explicit)
    path.write_text(json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
