# -*- coding: utf-8 -*-
import random
import unittest

from core.game.trpg import gm, system
from core.game.trpg.packs import PACKS, get_pack
from core.game.trpg.session import TrpgSession
from core.game.trpg.store import CharacterStore


class SuccessLevelTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(system.success_level(1, 50), "critical")
        self.assertEqual(system.success_level(10, 50), "hard")       # 50//5 = 10
        self.assertEqual(system.success_level(50, 50), "success")
        self.assertEqual(system.success_level(51, 50), "failure")
        self.assertEqual(system.success_level(99, 50), "fumble")
        self.assertEqual(system.success_level(100, 99), "fumble")

    def test_require_hard_demotes_plain_success(self):
        self.assertEqual(system.success_level(40, 50, require_hard=True), "failure")
        self.assertEqual(system.success_level(10, 50, require_hard=True), "hard")

    def test_roll_ranges(self):
        rng = random.Random(42)
        for _ in range(200):
            self.assertTrue(1 <= system.roll_d100(rng) <= 100)


class CharacterTest(unittest.TestCase):
    def test_create_character_applies_pack_and_bonuses(self):
        pack = get_pack("fantasy")
        character = system.create_character(
            name="アレン", occupation="魔術師", background="塔の弟子",
            pack=pack, interest_skills=["説得"], rng=random.Random(7),
            abilities={name: 50 for name in system.ABILITIES})
        self.assertEqual(character["pack_id"], "fantasy")
        self.assertIn("魔法", character["skills"])          # パック追加技能
        self.assertNotIn("電子機器", character["skills"])    # パック除外技能
        self.assertEqual(character["skills"]["魔法"], 5 + system.OCCUPATION_BONUS)
        self.assertEqual(character["skills"]["説得"], 10 + system.INTEREST_BONUS)
        self.assertEqual(character["max_hp"], 50 // 5 + 10)
        self.assertEqual(character["hp"], character["max_hp"])
        self.assertNotIn("mental", character)               # ホラーでないので精神ステータス無し

    def test_horror_pack_has_mental(self):
        pack = get_pack("modern_horror")
        character = system.create_character(
            name="ユイ", occupation="高校生", background="", pack=pack,
            abilities={name: 60 for name in system.ABILITIES})
        self.assertEqual(character["mental"], 60)
        self.assertEqual(character["max_mental"], 60)

    def test_abilities_roll_range(self):
        abilities = system.roll_abilities(random.Random(3))
        self.assertEqual(set(abilities), set(system.ABILITIES))
        self.assertTrue(all(15 <= v <= 90 and v % 5 == 0 for v in abilities.values()))

    def test_create_character_uses_given_abilities_as_is(self):
        # 振り直し経路の基礎: 作成ビューがロールした能力値をそのまま渡す。
        pack = get_pack("modern_horror")
        given = {"筋力": 70, "敏捷": 65, "体力": 60, "知力": 55, "精神": 80, "魅力": 45}
        character = system.create_character(
            name="レン", occupation="看護師", background="", pack=pack,
            abilities=given)
        self.assertEqual(character["abilities"], given)
        self.assertEqual(character["max_hp"], 60 // 5 + 10)
        self.assertEqual(character["dodge"], 65 // 2)
        self.assertEqual(character["max_mental"], 80)

    def test_full_sheet_text_includes_all_skills(self):
        pack = get_pack("fantasy")
        character = system.create_character(
            name="アレン", occupation="戦士", background="村育ち", pack=pack,
            abilities={name: 50 for name in system.ABILITIES})
        text = system.full_sheet_text(character)
        for skill, value in character["skills"].items():
            self.assertIn(f"{skill}{value}", text)
        for ability in system.ABILITIES:
            self.assertIn(ability, text)
        self.assertIn("村育ち", text)
        self.assertIn("たいまつ", text)
        # 群見出しが付く
        self.assertIn("知覚", text)
        self.assertIn("身体・戦闘", text)


class PackTest(unittest.TestCase):
    def test_packs_shape(self):
        for pack in PACKS.values():
            with self.subTest(pack=pack["id"]):
                self.assertTrue(pack["occupations"])
                scenario = pack["scenario"]
                for key in ("title", "premise", "handout", "locations", "npcs", "clues", "endings"):
                    self.assertIn(key, scenario)
                table = system.skill_table_for_pack(pack)
                for skills in pack["occupations"].values():
                    for skill in skills:
                        self.assertIn(skill, table)


def _session(pack_id="modern_mystery"):
    pack = get_pack(pack_id)
    characters = {
        111: system.create_character(
            name="探偵A", occupation="探偵", background="", pack=pack,
            abilities={name: 50 for name in system.ABILITIES}),
        222: system.create_character(
            name="記者B", occupation="記者", background="", pack=pack,
            abilities={name: 50 for name in system.ABILITIES}),
    }
    return TrpgSession(channel_id=999, thread_id=555, host_id=111,
                       pack=pack, scenario=pack["scenario"], characters=characters)


class SessionTest(unittest.TestCase):
    def test_declarations_skip_ooc_and_strangers(self):
        session = _session()
        self.assertTrue(session.add_declaration(111, "マスターに封筒のことを聞く"))
        self.assertFalse(session.add_declaration(111, "// これは相談"))
        self.assertFalse(session.add_declaration(333, "部外者"))
        self.assertEqual(len(session.declarations), 1)

    def test_pending_checks_validated_and_rolled_by_owner(self):
        session = _session()
        accepted = session.set_pending_checks([
            {"user_id": 111, "skill": "観察", "modifier": -10, "reason": "封筒を探す"},
            {"user_id": 111, "skill": "存在しない技能"},
            {"user_id": 333, "skill": "観察"},
        ])
        self.assertEqual(len(accepted), 1)
        self.assertIsNone(session.roll_pending_check(222, random.Random(1)))
        result = session.roll_pending_check(111, random.Random(1))
        self.assertIsNotNone(result)
        self.assertEqual(result["base"], 25 + system.OCCUPATION_BONUS)
        self.assertEqual(result["effective"], result["base"] - 10)
        self.assertEqual(result["level"], system.success_level(
            result["roll"], result["effective"]))
        self.assertEqual(len(session.check_results), 1)
        self.assertEqual(session.pending_checks, [])

    def test_deltas_whitelist_and_clamp(self):
        session = _session()
        character = session.character_of(111)
        applied = session.apply_deltas([
            {"type": "hp", "user_id": 111, "amount": -999},
            {"type": "hp", "user_id": 111, "amount": 5},
            {"type": "item", "user_id": 111, "item": "鍵"},
            {"type": "item", "user_id": 111, "item": "鍵", "remove": True},
            {"type": "scene", "name": "川沿いの倉庫"},
            {"type": "unknown", "user_id": 111},
        ])
        self.assertEqual(character["hp"], 5)  # -20 にクランプ後 +5
        self.assertNotIn("鍵", character["items"])
        self.assertEqual(session.scene, "川沿いの倉庫")
        self.assertTrue(applied)

    def test_reveal_only_once(self):
        session = _session()
        self.assertEqual(len(session.reveal(["envelope"])), 1)
        self.assertEqual(session.reveal(["envelope"]), [])
        self.assertEqual(session.reveal(["nope"]), [])

    def test_serialization_roundtrip(self):
        session = _session("modern_horror")
        session.apply_deltas([{"type": "mental", "user_id": 111, "amount": -5}])
        data = session.to_dict()
        restored = TrpgSession.from_dict(data, get_pack("modern_horror"))
        self.assertEqual(restored.thread_id, 555)
        self.assertEqual(restored.character_of(111)["mental"],
                         session.character_of(111)["mental"])
        self.assertEqual(restored.player_ids, [111, 222])


class GmParseTest(unittest.TestCase):
    def test_parse_plain_and_fenced(self):
        self.assertEqual(gm.parse_gm_json('{"narration": "x"}'), {"narration": "x"})
        self.assertEqual(gm.parse_gm_json('前置き\n```json\n{"a": 1}\n```'), {"a": 1})
        self.assertIsNone(gm.parse_gm_json("json ではない"))
        self.assertIsNone(gm.parse_gm_json(None))

    def test_fallback_resolution_shape(self):
        session = _session()
        outcome = gm.fallback_resolution(session, session.declarations)
        for key in ("narration", "npc_lines", "check_requests", "reveals", "deltas", "ended"):
            self.assertIn(key, outcome)

    def test_resolve_context_hides_locked_clue_text_and_npc_secrets(self):
        session = _session()
        messages = gm.build_resolve_messages(session, [], [])
        context = messages[1]["content"]
        scenario = session.scenario
        locked_text = scenario["clues"][0]["text"]
        self.assertNotIn(locked_text, context)
        for npc in scenario["npcs"]:
            if npc.get("secret"):
                self.assertNotIn(npc["secret"], context)


class StoreTest(unittest.TestCase):
    def test_roundtrip(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            store = CharacterStore(Path(tmp) / "chars.json")
            pack = get_pack("modern_mystery")
            character = system.create_character(
                name="A", occupation="探偵", background="", pack=pack,
                abilities={name: 50 for name in system.ABILITIES})
            store.put(111, character)
            reloaded = CharacterStore(Path(tmp) / "chars.json")
            self.assertEqual(reloaded.get(111, "modern_mystery")["name"], "A")
            self.assertIsNone(reloaded.get(111, "fantasy"))

    def test_delete_roundtrip(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chars.json"
            store = CharacterStore(path)
            pack = get_pack("modern_mystery")
            character = system.create_character(
                name="A", occupation="探偵", background="", pack=pack,
                abilities={name: 50 for name in system.ABILITIES})
            self.assertFalse(store.delete(111, "modern_mystery"))
            store.put(111, character)
            self.assertTrue(store.delete(111, "modern_mystery"))
            self.assertIsNone(store.get(111, "modern_mystery"))
            self.assertFalse(store.delete(111, "modern_mystery"))
            # 永続化先からも消えている
            self.assertIsNone(CharacterStore(path).get(111, "modern_mystery"))


if __name__ == "__main__":
    unittest.main()
