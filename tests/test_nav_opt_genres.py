# -*- coding: utf-8 -*-
"""導線最適化 S6/S7（ラベル是正・1件ジャンル吸収）の固定テスト。"""
import unittest


class GenreAbsorptionTest(unittest.TestCase):
    def test_general_translation_absorbed_into_custom(self):
        from cogs.general import GENERAL_ACTIONS, GENERAL_GENRES

        self.assertNotIn("translation", GENERAL_GENRES)
        self.assertNotIn("translation", GENERAL_ACTIONS)
        values = [value for _label, value in GENERAL_ACTIONS["custom"]]
        self.assertIn("translation_settings", values)
        total = sum(len(items) for items in GENERAL_ACTIONS.values())
        self.assertEqual(total, 73)  # RTA 個別ボード8件を統合ボード1件に集約（76−8＋1）、その後 即抜けRTAボード追加で +1、おみくじ（新ジャンル「占い」）追加で +1、ぬるぽRTAボード追加で +1、天気（新ジャンル「ユーティリティ」）追加で +1、サーバー対抗ランキング追加で +1、背景透過・絵文字/スタンプ化追加で +1、オプトアウト設定追加で +1、Logfare 撤去で fastooler状態・画像モデル設定・!generate 入口の3件を削除で −3

    def test_support_single_action_genres_absorbed(self):
        from cogs.support import SUPPORT_ACTIONS_BY_GENRE, SUPPORT_GENRES

        self.assertNotIn("language", SUPPORT_GENRES)
        self.assertNotIn("event", SUPPORT_GENRES)
        # サーバーアシスト再編: assist ジャンルも吸収し、各機能が既存
        # ジャンルの一級アクションになった（旧ハブ1件→各機能23件）。
        self.assertNotIn("assist", SUPPORT_GENRES)
        automation = [value for _label, value in SUPPORT_ACTIONS_BY_GENRE["automation"]]
        notices = [value for _label, value in SUPPORT_ACTIONS_BY_GENRE["notices"]]
        moderation = [value for _label, value in SUPPORT_ACTIONS_BY_GENRE["moderation"]]
        self.assertIn("language", notices)
        self.assertIn("giveaway", moderation)
        self.assertIn("assist_welcome", automation)
        self.assertIn("assist_automod", moderation)
        # 導線最適化 U2: 1件ジャンル「rta」は boardnotify へ吸収され、
        # ジャンル自体が無い（旧保存ジャンルはエイリアスで boardnotify へ）。
        self.assertNotIn("rta", SUPPORT_GENRES)
        self.assertIn("sokunuke_settings",
                      [value for _label, value in SUPPORT_ACTIONS_BY_GENRE["boardnotify"]])
        total = sum(len(items) for items in SUPPORT_ACTIONS_BY_GENRE.values())
        # 機能数再編: 55件 −旧 bumprta_* 4件 −旧 sns_notify 1件 ＋分割で増えた31件 = 81件。Luna AI 追加で 82件、人物分析（新ジャンル analysis）追加で 83件、サーバー分析追加で 84件、DiscordServers.io 入口（bumprta_dsio）追加で 85件、DISCOM 入口（bumprta_discom）追加で 86件、地震情報（automation）追加で 87件、ニュース通知（automation）追加で 88件。即抜けRTA設定の統合（rta 5件→設定パネル1件）で 84件。WORLD BOX連携（worldbox_link、notices）追加で 85件。コメントガチャ設定（commentgacha、automation）追加で 86件。
        self.assertEqual(total, 86)

    def test_genre_aliases_cover_absorbed_genres(self):
        from cogs.general import GENERAL_GENRE_ALIASES
        from cogs.support import SUPPORT_GENRE_ALIASES

        self.assertEqual(GENERAL_GENRE_ALIASES["translation"], "custom")
        self.assertEqual(SUPPORT_GENRE_ALIASES["language"], "automation")
        self.assertEqual(SUPPORT_GENRE_ALIASES["event"], "moderation")
        self.assertEqual(SUPPORT_GENRE_ALIASES["assist"], "automation")
        # 導線最適化 U2: rta 吸収後の移行先は boardnotify。
        self.assertEqual(SUPPORT_GENRE_ALIASES["rta"], "boardnotify")
        self.assertEqual(SUPPORT_GENRE_ALIASES["bumprta"], "boardnotify")
        self.assertEqual(SUPPORT_GENRE_ALIASES["sokunuke"], "boardnotify")


class VoiceTriggerLabelTest(unittest.TestCase):
    """S6→ラウンド2: /support の voice_trigger ラベルがサーバー設定であることを示すこと。"""

    def test_label_matches_panel(self):
        from core.general.action_registry import build_support_actions
        from cogs.support import SUPPORT_ACTIONS, SUPPORT_ACTIONS_BY_GENRE, SUPPORT_GENRES

        specs = build_support_actions(SUPPORT_ACTIONS, SUPPORT_ACTIONS_BY_GENRE, SUPPORT_GENRES)
        spec = next(s for s in specs if s.value == "voice_trigger")
        self.assertEqual(spec.label, "音声トリガーのサーバー設定")
        self.assertEqual(spec.id, "support:voice_trigger")


if __name__ == "__main__":
    unittest.main()
