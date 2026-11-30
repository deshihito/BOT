# -*- coding: utf-8 -*-
"""AI TRPG の GM 層（DeepAI Code 経由、free-only は既存ルートが担保）。

GM は構造化 JSON だけを返し、状態変更は提案に留まる（適用は
session.apply_deltas のホワイトリスト検証を通る）。AI が使えない・
壊れた JSON を返した場合は、パック同梱の公式台本と定型解決で
セッションが止まらないようにする（フォールバック）。
秘密情報（NPC の secret、未開示の手がかり）は、開示条件を満たすまで
GM への文脈にも含めない。
"""
from __future__ import annotations

import json
import logging
import re

from core.game.trpg.packs import get_pack

logger = logging.getLogger(__name__)

_PREFERRED_MODEL_HINT = "claude-haiku"
_MAX_NARRATION = 1200


async def _pick_model() -> str | None:
    """free 一覧から GM 既定モデルを選ぶ（ベンチ首位の haiku 系を優先）。"""
    try:
        from core.general.ai import ai_deepai_code

        models = await ai_deepai_code.fetch_models()
    except Exception:
        logger.debug("TRPG GM: モデル一覧の取得に失敗しました", exc_info=True)
        return None
    ids = [str(m.get("id") or "") for m in models if m.get("id")]
    for model_id in ids:
        if _PREFERRED_MODEL_HINT in model_id:
            return model_id
    return ids[0] if ids else None


async def _chat(messages: list[dict], *, max_tokens: int = 1600) -> str | None:
    model = await _pick_model()
    if not model:
        return None
    try:
        from core.general.ai import ai_deepai_code

        return await ai_deepai_code.chat(model, messages, max_tokens=max_tokens)
    except Exception:
        logger.info("TRPG GM: DeepAI Code の呼び出しに失敗したため定型解決に落とします", exc_info=True)
        return None


def parse_gm_json(text: str | None) -> dict | None:
    """GM の応答から JSON オブジェクトを取り出す（コードフェンス・前置きを許容）。"""
    if not text:
        return None
    stripped = re.sub(r"```(?:json)?", "", text)
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(stripped[start:end + 1])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


# ----------------------------------------------------------------------
# シナリオ生成（自動生成シナリオ。失敗時はパック同梱の公式台本）
# ----------------------------------------------------------------------

def _scenario_context(pack: dict, *, include_secrets: bool) -> dict:
    scenario = pack["scenario"]
    data = {
        "title": scenario["title"],
        "premise": scenario["premise"],
        "handout": scenario["handout"],
        "locations": scenario["locations"],
        "npcs": [
            {k: npc.get(k, "") for k in ("name", "personality", "knows")}
            | ({"secret": npc.get("secret", "")} if include_secrets else {})
            for npc in scenario["npcs"]
        ],
        "endings": scenario["endings"],
    }
    return data


async def generate_scenario(pack: dict) -> dict:
    """テーマパックから台本を1本生成する。失敗したら公式台本を返す。"""
    prompt = (
        f"あなたは TRPG のシナリオ作者です。テーマ「{pack['name']}」（{pack['tone']}）で、"
        "Discord で60〜90分で遊べる短編シナリオの台本を JSON だけで作ってください。"
        "キーは title, premise, handout, locations(3〜5件), npcs([{name, personality, knows, secret}]), "
        "clues([{id, text, gate}]), endings(2件) です。手がかりは2〜3件、秘密は npcs と clues の gate の裏に置き、"
        "プレイヤーが知る前提情報は handout にだけ書いてください。"
    )
    text = await _chat([{"role": "user", "content": prompt}], max_tokens=2000)
    data = parse_gm_json(text)
    if data and all(key in data for key in ("title", "premise", "locations", "npcs", "endings")):
        data.setdefault("handout", "")
        data.setdefault("clues", [])
        return data
    return pack["scenario"]


# ----------------------------------------------------------------------
# シーン解決
# ----------------------------------------------------------------------

def build_resolve_messages(session, declarations: list[dict], check_results: list[dict]) -> list[dict]:
    pack = get_pack(session.pack_id)
    scenario = session.scenario
    # 未開示の手がかりと NPC の秘密は、解禁済みの分だけ文脈に入れる。
    revealed_clues = [c for c in scenario.get("clues", []) if c.get("id") in session.revealed]
    locked_clues = [c for c in scenario.get("clues", []) if c.get("id") not in session.revealed]
    npcs = []
    for npc in scenario.get("npcs", []):
        entry = {"name": npc.get("name"), "personality": npc.get("personality"), "knows": npc.get("knows")}
        npcs.append(entry)
    party = []
    for uid, character in session.characters.items():
        party.append({
            "user_id": int(uid), "name": character["name"], "occupation": character["occupation"],
            "hp": character["hp"], "max_hp": character["max_hp"],
            "skills": character["skills"], "abilities": character["abilities"],
            "items": character["items"],
            **({"mental": character["mental"]} if "mental" in character else {}),
        })
    system_prompt = (
        "あなたは TRPG のゲームマスターです。" + pack["tone"] +
        "プレイヤーの宣言と、コードが確定した判定結果（事実として覆せない）を受けて、場面の結果を語ってください。"
        "出力は JSON のみ。キーは narration（描写と結果、1200字以内）, npc_lines（[{name, line}]), "
        "check_requests（[{user_id, skill, modifier, require_hard, reason}]、必要な時だけ最大で人数分）, "
        "reveals（開示条件を満たした手がかりの id の配列）, "
        "deltas（[{type: hp|mental|item|flag|scene, user_id, amount, item, remove, name, value}]、必要な時だけ）, "
        "ended（bool）, epilogue（ended の時だけ）。"
        "判定の成否は自分で決めず、必ず check_requests でプレイヤーに振らせてください。"
        "秘密は、プレイヤーの行動が gate を満たした時だけ reveals に入れてください。"
    )
    context = {
        "scenario": {
            "title": scenario.get("title"), "premise": scenario.get("premise"),
            "locations": scenario.get("locations"), "npcs": npcs,
            "revealed_clues": revealed_clues,
            "locked_clue_gates": [{"id": c.get("id"), "gate": c.get("gate")} for c in locked_clues],
            "endings": scenario.get("endings"),
        },
        "scene": session.scene,
        "round": session.round,
        "party": party,
        "flags": session.flags,
        "recent_log": session.log[-8:],
        "declarations": declarations,
        "check_results": check_results,
    }
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]


def fallback_resolution(session, declarations: list[dict]) -> dict:
    """AI が使えない時の定型解決（進行は止めない）。"""
    names = "、".join(d["name"] for d in declarations) or "一行"
    location = session.scene
    return {
        "narration": (
            f"{names}の行動で、{location}の状況は少しずつ動き始めた。"
            "手がかりはまだ奥にありそうだ。次の行動を宣言してほしい。"
        ),
        "npc_lines": [],
        "check_requests": [],
        "reveals": [],
        "deltas": [],
        "ended": False,
    }


async def resolve_turn(session, declarations: list[dict], check_results: list[dict]) -> dict:
    text = await _chat(build_resolve_messages(session, declarations, check_results), max_tokens=1800)
    data = parse_gm_json(text)
    if not data or "narration" not in data:
        return fallback_resolution(session, declarations)
    data["narration"] = str(data.get("narration") or "")[:_MAX_NARRATION]
    for key, default in (("npc_lines", []), ("check_requests", []), ("reveals", []), ("deltas", [])):
        if not isinstance(data.get(key), list):
            data[key] = default
    data["ended"] = bool(data.get("ended"))
    return data
