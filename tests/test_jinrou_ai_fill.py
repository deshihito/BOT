"""人狼 AI補完（core/game/jinrou/ai_fill.py）のテスト。

生成（LLM）はモックに差し替え、通信はしない。担保するのは仕様 §11 のうち
自動テストで確認できるもの: 情報隔離の文脈構築、JSON 検証、定型
フォールバックで試合が進むこと、レート対象外、スナップショット復帰、
AI補完 OFF の通常戦に影響しないこと（既存テスト群が別途担保）。
"""
import json
import random
import types
import unittest
from unittest import mock

from core.game.jinrou import ai_fill, jinrou_review, jinrou_snapshot
from core.game.jinrou.game import JinrouGame
from core.game.jinrou.lifecycle import LifecycleMixin


def member(uid, name=None):
    return types.SimpleNamespace(id=uid, display_name=name or f"user{uid}",
                                 name=name or f"user{uid}", mention=f"<@{uid}>", bot=False)


class FakeChannel:
    def __init__(self):
        self.sent = []
        self.guild = types.SimpleNamespace(id=777, get_member=lambda uid: None)

    async def send(self, content=None, **kwargs):
        self.sent.append(content)
        return types.SimpleNamespace(id=999)


def make_ai_game(humans=2, seed=7):
    """人間2人 + AI5席の AI補完戦を用意し、固定プリセットで役職を配る。"""
    game = JinrouGame()
    game.ai_fill = True
    game.game_channel = FakeChannel()
    game.players = [member(1, "ひと"), member(2, "ふたり")]
    created = ai_fill.fill_seats(game, rng=random.Random(seed))
    assert len(created) == 5 and len(game.players) == 7
    LifecycleMixin().assign_roles(game)
    # テストでは役職の座席を固定する（人間: 村人・騎士 / AI: 人狼・人狼・占い師・霊媒師・村人）
    fixed = ["一般通過あごむに", "騎士", "人狼", "人狼", "占い師", "霊媒師", "一般通過あごむに"]
    for p, role in zip(game.players, fixed):
        game.roles[p.id] = role
        game.display_roles[p.id] = role
    game.alive_players = list(game.players)
    game.is_running = True
    return game


def role_of(game, role):
    return next(p for p in game.players if game.roles[p.id] == role)


class FillAndRolesTest(unittest.TestCase):
    def test_virtual_player_is_clearly_ai(self):
        vp = ai_fill.VirtualPlayer(-5, "ルル")
        self.assertEqual(vp.display_name, "ルル")
        self.assertIn("🤖", vp.mention)
        self.assertLess(vp.id, 0)  # 実在ユーザー ID と衝突しない負数

    def test_fill_seats_to_seven(self):
        game = make_ai_game()
        self.assertEqual(len(game.ai_players), 5)
        names = [p.display_name for p in game.players]
        self.assertEqual(len(set(names)), 7)  # 名前は重ならない
        strengths = sorted(p["strength"] for p in game.ai_players.values())
        self.assertEqual(strengths, ["中", "中", "弱", "弱", "強"])  # 強1・中2・弱2

    def test_preset_roles(self):
        game = make_ai_game()
        from collections import Counter
        self.assertEqual(Counter(game.roles.values()), Counter(ai_fill.ROLE_PRESET))

    def test_no_fill_when_enough_humans(self):
        game = JinrouGame()
        game.players = [member(i) for i in range(1, 8)]
        self.assertEqual(ai_fill.fill_seats(game, rng=random.Random(1)), [])
        self.assertEqual(game.ai_players, {})


class ContextIsolationTest(unittest.TestCase):
    def _all_keys(self, obj):
        keys = set()
        if isinstance(obj, dict):
            for k, v in obj.items():
                keys.add(k)
                keys |= self._all_keys(v)
        elif isinstance(obj, list):
            for v in obj:
                keys |= self._all_keys(v)
        return keys

    def test_context_has_no_role_map(self):
        game = make_ai_game()
        villager = next(p for p in game.players
                        if ai_fill.is_ai(game, p.id) and game.roles[p.id] == "一般通過あごむに")
        ctx = ai_fill.build_context(game, villager.id, "discussion")
        self.assertNotIn("roles", self._all_keys(ctx))
        self.assertEqual(ctx["self"]["role"], "一般通過あごむに")
        self.assertEqual(ctx["self"]["divine_results"], [])
        self.assertEqual(ctx["self"]["wolf_partners"], [])

    def test_seer_private_result_not_leaked_to_villager(self):
        game = make_ai_game()
        seer = role_of(game, "占い師")
        wolf = role_of(game, "人狼")
        ai_fill._set_seer_action(game, seer.id, wolf.id)  # 占い結果は seer の私的情報
        villager = next(p for p in game.players
                        if p.id not in (seer.id, wolf.id) and game.roles[p.id] != "人狼")
        ctx_text = json.dumps(ai_fill.build_context(game, villager.id, "vote"), ensure_ascii=False)
        self.assertNotIn("divine_results\": [{\"day\"", ctx_text.replace(" ", ""))
        seer_ctx = ai_fill.build_context(game, seer.id, "discussion")
        self.assertEqual(seer_ctx["self"]["divine_results"][0]["result"], "黒")
        self.assertEqual(seer_ctx["self"]["divine_results"][0]["target"], wolf.display_name)

    def test_wolf_partners_shared_only_between_wolves(self):
        game = make_ai_game()
        wolves = [p for p in game.players if game.roles[p.id] == "人狼"]
        ctx = ai_fill.build_context(game, wolves[0].id, "night")
        self.assertIn(wolves[1].display_name, ctx["self"]["wolf_partners"])
        # 人狼の夜の合法対象に仲間の人狼は含まれない
        self.assertNotIn(wolves[1].display_name, ctx["legal_targets"])


class ParseResponseTest(unittest.TestCase):
    def test_valid_json(self):
        out = ai_fill.parse_response('{"speech": "あの人が怪しい", "memo": "様子見"}',
                                     "discussion", ["A", "B"])
        self.assertEqual(out["speech"], "あの人が怪しい")

    def test_fenced_json_and_truncation(self):
        out = ai_fill.parse_response('```json\n{"speech": "' + "あ" * 200 + '"}\n```',
                                     "discussion", [])
        self.assertEqual(len(out["speech"]), ai_fill.SPEECH_MAX_CHARS)

    def test_target_must_match_legal_names(self):
        self.assertIsNone(ai_fill.parse_response('{"target_name": "別人"}', "vote", ["A", "B"]))
        out = ai_fill.parse_response('{"target_name": "B"}', "vote", ["A", "B"])
        self.assertEqual(out["target_name"], "B")

    def test_broken_json_is_none(self):
        self.assertIsNone(ai_fill.parse_response("not json", "vote", ["A"]))
        self.assertIsNone(ai_fill.parse_response(None, "vote", ["A"]))


class FallbackTest(unittest.TestCase):
    def test_fallback_speech_names_a_suspect(self):
        game = make_ai_game()
        speaker = game.alive_players[2]
        speech = ai_fill.fallback_speech(game, speaker.id, rng=random.Random(3))
        others = {p.display_name for p in game.alive_players if p.id != speaker.id}
        self.assertTrue(any(name in speech for name in others))

    def test_fallback_vote_picks_most_suspected(self):
        game = make_ai_game()
        target = game.alive_players[3]
        voter = game.alive_players[0]
        game.ai_public_log = [
            {"name": "x", "text": f"{target.display_name}さんが怪しい"},
            {"name": "y", "text": f"やっぱり{target.display_name}さんだと思う"},
        ]
        self.assertEqual(ai_fill.fallback_target(game, voter.id, "vote"), target.id)

    def test_wolf_fallback_prefers_claimed_seer(self):
        game = make_ai_game()
        wolf = role_of(game, "人狼")
        seer = role_of(game, "占い師")
        game.ai_claims = [{"name": seer.display_name, "claim": "占い師です"}]
        self.assertEqual(ai_fill.fallback_target(game, wolf.id, "night"), seer.id)


class OrchestrationFallbackTest(unittest.IsolatedAsyncioTestCase):
    async def test_all_calls_fail_but_game_progresses(self):
        game = make_ai_game()
        game.day_count = 1
        with mock.patch.object(ai_fill, "call_ai", new=mock.AsyncMock(return_value=None)):
            await ai_fill.ai_night_actions(game)
            await ai_fill.ai_votes(game)
        # 夜: 人狼の襲撃・占い・騎士の守護が night_actions に入る
        wolves = [p for p in game.players if game.roles[p.id] == "人狼"]
        self.assertTrue(any(w.id in game.night_actions for w in wolves))
        seer = role_of(game, "占い師")
        self.assertIn(seer.id, game.night_actions)
        self.assertEqual(len(game.ai_private[seer.id]["divine"]), 1)  # 結果が私的情報へ
        # AI席の夜役職（占い師・騎士）は全員分が確定していること
        for p in game.players:
            if ai_fill.is_ai(game, p.id) and game.roles[p.id] in ("占い師", "騎士"):
                self.assertIn(p.id, game.night_actions)
        # 投票: 全 AI席が合法な投票先を持つ
        for p in game.players:
            if ai_fill.is_ai(game, p.id):
                voted = int(game.voted_count[p.id])
                self.assertIn(voted, {q.id for q in game.alive_players})
                self.assertNotEqual(voted, p.id)
        self.assertTrue(game.ai_fallbacks)  # 定型処理の記録が残る

    async def test_discussion_posts_speeches_and_log(self):
        game = make_ai_game()
        game.in_discussion = True

        async def fake_call(g, pid, scene):
            return {"speech": "様子を見ています", "target_name": None,
                    "claim": None, "memo": "メモ"}

        with mock.patch.object(ai_fill, "call_ai", new=fake_call):
            with mock.patch.object(ai_fill.asyncio, "sleep", new=mock.AsyncMock()):
                await ai_fill.ai_discussion_round(game, 1)
        speeches = [c for c in game.game_channel.sent if c and "：" in str(c)]
        self.assertEqual(len(speeches), 5)
        self.assertTrue(all("🤖" in str(c) for c in speeches))  # AI と分かる表示
        self.assertEqual(len(game.ai_public_log), 5)
        for pid in game.ai_players:
            self.assertEqual(game.ai_private[pid]["memo"], "メモ")


class EloGuardTest(unittest.IsolatedAsyncioTestCase):
    async def test_ai_game_skips_elo(self):
        from core.game.jinrou.entry import JinrouCog
        cog = JinrouCog.__new__(JinrouCog)
        game = make_ai_game()
        with mock.patch("core.game.jinrou.entry.get_player_rating",
                        new=mock.AsyncMock(side_effect=AssertionError("呼ばれてはいけない"))):
            await cog._process_elo_ratings(game, winner_is_wolf=False)  # 例外なく終わる


class SnapshotAiTest(unittest.TestCase):
    def test_snapshot_roundtrip_keeps_ai_state(self):
        game = make_ai_game()
        game.game_channel = types.SimpleNamespace(id=555, guild=types.SimpleNamespace(id=777))
        seer = role_of(game, "占い師")
        wolf = role_of(game, "人狼")
        ai_fill._set_seer_action(game, seer.id, wolf.id)
        state = jinrou_snapshot.build_state(game, "day_start")
        self.assertIsNotNone(state)
        json.dumps(state)  # JSON 化できること
        ai_refs = [r for r in state["players"] if r.get("ai")]
        self.assertEqual(len(ai_refs), 5)
        self.assertTrue(state["ai_fill"])

        def resolve(ref):
            if ref.get("ai"):
                return ai_fill.VirtualPlayer(ref["id"], ref["name"])
            return member(ref["id"], ref["name"])

        restored = JinrouGame()
        self.assertTrue(jinrou_snapshot.apply_state(restored, state, resolve))
        self.assertTrue(restored.ai_fill)
        self.assertEqual(len(restored.ai_players), 5)
        self.assertEqual(restored.ai_private[seer.id]["divine"][0]["result"], "黒")
        self.assertTrue(all(isinstance(p, ai_fill.VirtualPlayer)
                            for p in restored.players if p.id in restored.ai_players))


if __name__ == "__main__":
    unittest.main()
