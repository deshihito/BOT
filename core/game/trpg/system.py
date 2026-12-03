# -*- coding: utf-8 -*-
"""AI TRPG のコアシステム（d100 技能％型、Discord 非依存の純ロジック）。

作法は d100 汎用 TRPG の範囲（技能値以下で成功）に留め、特定システムの
固有名・固有データは使わない。能力値・技能・成功度はすべて AGO 独自の
設計値。ダイスと成功度はコードが確定し、GM（LLM）は覆せない。
"""
from __future__ import annotations

import random

#: 能力値（全て％値として扱い、技能と同じ作法で判定する）
ABILITIES = ("筋力", "敏捷", "体力", "知力", "精神", "魅力")

#: コア技能 {名前: (群, 初期値)}。テーマパックが差し替え・追加できる。
CORE_SKILLS: dict[str, tuple[str, int]] = {
    # 知覚
    "観察": ("知覚", 25),
    "聞き耳": ("知覚", 20),
    "追跡": ("知覚", 10),
    "第六感": ("知覚", 10),
    # 対人
    "説得": ("対人", 10),
    "交渉": ("対人", 5),
    "威圧": ("対人", 15),
    "嘘を見抜く": ("対人", 5),
    "変装": ("対人", 5),
    # 知識・技術
    "医学": ("知識・技術", 5),
    "応急手当": ("知識・技術", 30),
    "機械修理": ("知識・技術", 10),
    "電子機器": ("知識・技術", 5),
    "運転": ("知識・技術", 20),
    "学問": ("知識・技術", 5),
    # 身体・戦闘
    "運動": ("身体・戦闘", 20),
    "隠れる": ("身体・戦闘", 20),
    "鍵開け": ("知識・技術", 5),
    "近接戦闘": ("身体・戦闘", 25),
    "射撃": ("身体・戦闘", 20),
    "水泳": ("身体・戦闘", 20),
}

OCCUPATION_BONUS = 30   # 職業技能への上乗せ
INTEREST_BONUS = 20     # 興味技能への上乗せ
SKILL_CAP = 85          # 作成時の上限
MAX_REROLLS = 1         # 能力値の振り直し（全体で1回まで）

LEVEL_LABELS = {
    "critical": "決定的成功",
    "hard": "難しい成功",
    "success": "成功",
    "failure": "失敗",
    "fumble": "決定的失敗",
}
#: 成功とみなす段階
SUCCESS_LEVELS = ("critical", "hard", "success")


def roll_d100(rng: random.Random | None = None) -> int:
    return (rng or random).randint(1, 100)


def roll_dice(count: int, sides: int, rng: random.Random | None = None) -> int:
    r = rng or random
    return sum(r.randint(1, sides) for _ in range(count))


def success_level(roll: int, effective: int, *, require_hard: bool = False) -> str:
    """出目と実効技能値から成功度を確定する（コードだけが決める）。"""
    if roll == 1:
        level = "critical"
    elif roll >= 96 and roll > effective:
        level = "fumble"
    elif roll <= effective // 5:
        level = "hard"
    elif roll <= effective:
        level = "success"
    else:
        level = "failure"
    if require_hard and level == "success":
        level = "failure"
    return level


def is_success(level: str) -> bool:
    return level in SUCCESS_LEVELS


def roll_abilities(rng: random.Random | None = None) -> dict[str, int]:
    """能力値をダイス生成する（3d6×5、15〜90）。"""
    r = rng or random
    return {name: roll_dice(3, 6, r) * 5 for name in ABILITIES}


def max_hp_for(abilities: dict[str, int]) -> int:
    return int(abilities.get("体力", 50)) // 5 + 10


def dodge_for(abilities: dict[str, int]) -> int:
    return int(abilities.get("敏捷", 50)) // 2


def skill_table_for_pack(pack: dict) -> dict[str, tuple[str, int]]:
    """テーマパックを適用した技能表を返す（差し替え・追加・除外）。"""
    table = dict(CORE_SKILLS)
    for name in pack.get("remove_skills", ()):
        table.pop(name, None)
    for name, spec in pack.get("extra_skills", {}).items():
        table[name] = tuple(spec)
    return table


def create_character(
    *,
    name: str,
    occupation: str,
    background: str,
    pack: dict,
    interest_skills: list[str] | tuple[str, ...] = (),
    rng: random.Random | None = None,
    abilities: dict[str, int] | None = None,
) -> dict:
    """キャラシート（素の dict）を作る。職業技能と興味技能にボーナスを載せる。"""
    table = skill_table_for_pack(pack)
    skills = {skill: base for skill, (_group, base) in table.items()}
    occupation_skills = pack.get("occupations", {}).get(occupation, [])
    for skill in occupation_skills:
        if skill in skills:
            skills[skill] = min(SKILL_CAP, skills[skill] + OCCUPATION_BONUS)
    for skill in interest_skills:
        if skill in skills:
            skills[skill] = min(SKILL_CAP, skills[skill] + INTEREST_BONUS)
    rolled = dict(abilities) if abilities else roll_abilities(rng)
    max_hp = max_hp_for(rolled)
    character = {
        "name": (name or "名無し").strip()[:32] or "名無し",
        "occupation": occupation,
        "background": (background or "")[:200],
        "pack_id": pack["id"],
        "abilities": rolled,
        "skills": skills,
        "max_hp": max_hp,
        "hp": max_hp,
        "dodge": dodge_for(rolled),
        "items": list(pack.get("starting_items", ())),
    }
    if pack.get("mental"):
        # 減少型の精神ステータスはテーマパックの任意ルール（ホラー系で有効）。
        character["max_mental"] = int(rolled.get("精神", 50))
        character["mental"] = character["max_mental"]
    return character


def abilities_text(abilities: dict) -> str:
    """能力値を ABILITIES の順で1行に並べる。"""
    return " ".join(f"{name}{abilities.get(name, 0)}" for name in ABILITIES)


def full_sheet_text(character: dict) -> str:
    """キャラシートの詳細テキスト（全技能を群ごとに表示）。"""
    # 群はパック適用後の技能表から引く（パック追加技能の群も正しく出す）。
    # packs は system を import しないが、循環を避けて遅延 import にする。
    from core.game.trpg.packs import get_pack

    table = skill_table_for_pack(get_pack(character.get("pack_id", "")))
    groups: dict[str, list[tuple[str, int]]] = {}
    group_of: dict[str, str] = {name: group for name, (group, _base) in table.items()}
    for skill, value in character["skills"].items():
        group = group_of.get(skill, "その他")
        groups.setdefault(group, []).append((skill, value))
    lines = [
        f"**{character['name']}**（{character['occupation']}）",
        f"HP {character['hp']}/{character['max_hp']}　回避 {character['dodge']}",
    ]
    if "mental" in character:
        lines.append(f"精神 {character['mental']}/{character['max_mental']}")
    lines.append(f"能力: {abilities_text(character['abilities'])}")
    lines.append("技能:")
    for group, skills in groups.items():
        joined = " ".join(f"{name}{value}" for name, value in skills)
        lines.append(f"　{group}: {joined}")
    if character.get("items"):
        lines.append("所持品: " + "、".join(character["items"]))
    if character.get("background"):
        lines.append(f"背景: {character['background']}")
    return "\n".join(lines)


def sheet_text(character: dict) -> str:
    """キャラシートの要約テキスト（パネル表示用）。"""
    abilities = " ".join(f"{k}{v}" for k, v in character["abilities"].items())
    strong = sorted(character["skills"].items(), key=lambda kv: -kv[1])[:6]
    skills = " ".join(f"{k}{v}" for k, v in strong)
    lines = [
        f"**{character['name']}**（{character['occupation']}）",
        f"HP {character['hp']}/{character['max_hp']}　回避 {character['dodge']}",
        f"能力: {abilities}",
        f"主な技能: {skills}",
    ]
    if "mental" in character:
        lines.insert(2, f"精神 {character['mental']}/{character['max_mental']}")
    if character.get("items"):
        lines.append("所持品: " + "、".join(character["items"]))
    if character.get("background"):
        lines.append(character["background"])
    return "\n".join(lines)
