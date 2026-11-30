# -*- coding: utf-8 -*-
"""AI TRPG のセッション状態（コードが正を持つ、Discord 非依存）。

状態は全て素の dict で JSON 化でき、game_restore にそのまま載る。
LLM はここにある事実（HP・判定結果・開示済み情報）を覆せない。
"""
from __future__ import annotations

import copy
import random

from core.game.trpg import system

MAX_PLAYERS = 4


class TrpgSession:
    def __init__(self, *, channel_id: int, thread_id: int | None, host_id: int,
                 pack: dict, scenario: dict, characters: dict[int, dict]):
        self.channel_id = int(channel_id)
        self.thread_id = int(thread_id) if thread_id else None
        self.host_id = int(host_id)
        self.pack_id = pack["id"]
        self.pack = pack
        self.scenario = scenario
        # {user_id(str): character dict}（JSON キーに合わせ文字列化）
        self.characters = {str(uid): copy.deepcopy(c) for uid, c in characters.items()}
        self.phase = "playing"  # playing / ended
        self.scene = scenario.get("locations", ["導入"])[0]
        self.round = 0
        self.declarations: list[dict] = []       # {user_id, name, text}
        self.pending_checks: list[dict] = []     # GM が要求した判定
        self.check_results: list[dict] = []      # コードが確定した判定結果
        self.revealed: list[str] = []            # 開示済み手がかり id
        self.flags: dict[str, bool] = {}
        self.log: list[str] = []                 # 直近の出来事の要約行
        self.resolving = False

    # ------------------------------------------------------------------
    @property
    def player_ids(self) -> list[int]:
        return [int(uid) for uid in self.characters]

    def character_of(self, user_id: int) -> dict | None:
        return self.characters.get(str(user_id))

    # ------------------------------------------------------------------
    def add_declaration(self, user_id: int, text: str) -> bool:
        if self.phase != "playing" or str(user_id) not in self.characters:
            return False
        text = (text or "").strip()
        if not text or text.startswith("//"):
            return False  # // 始まりはキャラ外発言として GM に渡さない
        self.declarations.append({
            "user_id": int(user_id),
            "name": self.characters[str(user_id)]["name"],
            "text": text[:1000],
        })
        return True

    # ------------------------------------------------------------------
    def set_pending_checks(self, requests: list[dict]) -> list[dict]:
        """GM の判定要求を検証して pending に積む（存在しない技能・対象は落とす）。"""
        accepted = []
        for req in requests or []:
            if not isinstance(req, dict):
                continue
            try:
                user_id = int(req.get("user_id"))
            except (TypeError, ValueError):
                continue
            character = self.character_of(user_id)
            if character is None:
                continue
            skill = str(req.get("skill") or "")
            if skill not in character["skills"] and skill not in character["abilities"]:
                continue
            accepted.append({
                "user_id": user_id,
                "skill": skill,
                "modifier": max(-50, min(50, int(req.get("modifier") or 0))),
                "require_hard": bool(req.get("require_hard")),
                "reason": str(req.get("reason") or "")[:100],
            })
        self.pending_checks = accepted
        return accepted

    def roll_pending_check(self, user_id: int, rng: random.Random | None = None) -> dict | None:
        """本人の pending 判定を1件振り、結果をコードが確定する。"""
        for index, check in enumerate(self.pending_checks):
            if check["user_id"] != int(user_id):
                continue
            character = self.character_of(user_id)
            base = character["skills"].get(check["skill"], character["abilities"].get(check["skill"], 0))
            effective = max(1, min(99, base + check["modifier"]))
            roll = system.roll_d100(rng)
            level = system.success_level(roll, effective, require_hard=check["require_hard"])
            result = {
                **check,
                "name": character["name"],
                "base": base,
                "effective": effective,
                "roll": roll,
                "level": level,
                "level_label": system.LEVEL_LABELS[level],
                "success": system.is_success(level),
            }
            del self.pending_checks[index]
            self.check_results.append(result)
            self.log.append(f"判定: {character['name']} の{check['skill']} {roll}→{result['level_label']}")
            return result
        return None

    # ------------------------------------------------------------------
    def apply_deltas(self, deltas: list[dict]) -> list[str]:
        """GM の状態変更提案をホワイトリスト検証して適用する。適用行を返す。"""
        applied = []
        for delta in deltas or []:
            if not isinstance(delta, dict):
                continue
            kind = delta.get("type")
            if kind == "hp" or kind == "mental":
                try:
                    user_id = int(delta.get("user_id"))
                    amount = int(delta.get("amount"))
                except (TypeError, ValueError):
                    continue
                character = self.character_of(user_id)
                if character is None:
                    continue
                amount = max(-20, min(20, amount))
                if kind == "hp":
                    character["hp"] = max(0, min(character["max_hp"], character["hp"] + amount))
                    applied.append(f"{character['name']} の HP {amount:+d}（{character['hp']}/{character['max_hp']}）")
                elif "mental" in character:
                    character["mental"] = max(0, min(character["max_mental"], character["mental"] + amount))
                    applied.append(f"{character['name']} の精神 {amount:+d}（{character['mental']}/{character['max_mental']}）")
            elif kind == "item":
                try:
                    user_id = int(delta.get("user_id"))
                except (TypeError, ValueError):
                    continue
                character = self.character_of(user_id)
                item = str(delta.get("item") or "")[:50]
                if character is None or not item:
                    continue
                if delta.get("remove"):
                    if item in character["items"]:
                        character["items"].remove(item)
                        applied.append(f"{character['name']} は {item} を失った")
                elif item not in character["items"]:
                    character["items"].append(item)
                    applied.append(f"{character['name']} は {item} を手に入れた")
            elif kind == "flag":
                name = str(delta.get("name") or "")[:50]
                if name:
                    self.flags[name] = bool(delta.get("value", True))
            elif kind == "scene":
                name = str(delta.get("name") or "")[:50]
                if name:
                    self.scene = name
                    applied.append(f"場面は「{name}」へ移った")
        return applied

    def reveal(self, clue_ids: list[str]) -> list[str]:
        """開示条件を満たした手がかりを解禁する（本文を返す）。"""
        texts = []
        for clue in self.scenario.get("clues", []):
            if clue.get("id") in (clue_ids or []) and clue["id"] not in self.revealed:
                self.revealed.append(clue["id"])
                texts.append(clue["text"])
        return texts

    # ------------------------------------------------------------------
    def party_status_text(self) -> str:
        lines = [f"場面: {self.scene}（{self.round}ラウンド目）"]
        for character in self.characters.values():
            line = f"{character['name']}（{character['occupation']}）HP {character['hp']}/{character['max_hp']}"
            if "mental" in character:
                line += f" 精神 {character['mental']}/{character['max_mental']}"
            if character["items"]:
                line += " 所持: " + "、".join(character["items"])
            lines.append(line)
        return "\n".join(lines)

    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "channel_id": self.channel_id,
            "thread_id": self.thread_id,
            "host_id": self.host_id,
            "pack_id": self.pack_id,
            "scenario": self.scenario,
            "characters": self.characters,
            "phase": self.phase,
            "scene": self.scene,
            "round": self.round,
            "pending_checks": self.pending_checks,
            "check_results": self.check_results,
            "revealed": self.revealed,
            "flags": self.flags,
            "log": self.log[-20:],
        }

    @classmethod
    def from_dict(cls, data: dict, pack: dict) -> "TrpgSession":
        session = cls(
            channel_id=data["channel_id"],
            thread_id=data.get("thread_id"),
            host_id=data["host_id"],
            pack=pack,
            scenario=data["scenario"],
            characters={int(uid): c for uid, c in data["characters"].items()},
        )
        session.phase = data.get("phase", "playing")
        session.scene = data.get("scene", session.scene)
        session.round = data.get("round", 0)
        session.pending_checks = data.get("pending_checks", [])
        session.check_results = data.get("check_results", [])
        session.revealed = data.get("revealed", [])
        session.flags = data.get("flags", {})
        session.log = data.get("log", [])
        return session
