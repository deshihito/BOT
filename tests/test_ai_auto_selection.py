"""Discord の !ai と /general が自動切替モデルと DeepAI 既定を扱うことを確認する。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch


ROOT = Path(__file__).resolve().parents[1]


def load_cog(name):
    # この PC には無関係な site-packages/cogs があるため、ファイルを直接ロードする。
    # ai は cogs 集約で core/general/ai/cog.py へ移った（cogs/ai.py は無い）。
    path = (ROOT / "core" / "general" / "ai" / "cog.py" if name == "ai"
            else ROOT / "cogs" / f"{name}.py")
    spec = importlib.util.spec_from_file_location(f"agobot_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Typing:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


def make_ctx():
    return SimpleNamespace(author=SimpleNamespace(id=123), message=SimpleNamespace(reference=None),
                           typing=lambda: Typing(), reply=AsyncMock())


class AiAutoSelectionTest(unittest.IsolatedAsyncioTestCase):
    async def test_ai_uses_router_for_auto_selection(self):
        ai = load_cog("ai")
        ctx = make_ctx()
        answer = ai.ai_provider_router.Answer("回答", "second", "same-model")
        with patch.object(ai.ai_preferences, "get_model", return_value="ai/auto"), \
             patch.object(ai.ai_provider_router, "enabled", return_value=True), \
             patch.object(ai.ai_provider_router, "chat", new_callable=AsyncMock,
                          return_value=answer) as chat:
            await ai.AICog.ai.callback(ai.AICog(None), ctx, prompt="質問")
        # 現在は履歴要否の判定 (ask_plain) + 本回答で同じ chat を2回使う。
        self.assertEqual(chat.await_count, 2)
        embed = ctx.reply.await_args.kwargs["embed"]
        self.assertEqual(embed.description, "回答")
        self.assertIn("same-model", embed.footer.text)
        self.assertIn("second", embed.footer.text)
        self.assertTrue(ctx.reply.await_args.kwargs["_agobot_skip_localization"])

    async def test_ai_defaults_to_deepai_code(self):
        ai = load_cog("ai")
        ctx = make_ctx()
        with patch.object(ai.ai_preferences, "get_model", return_value=None), \
             patch.object(ai.ai_deepai_code, "api_key", return_value="key"), \
             patch.object(ai.ai_deepai_code, "chat", new_callable=AsyncMock,
                          return_value='{"history": false}') as judge_chat, \
             patch.object(ai.ai_web_search, "answer_with_web_search", new_callable=AsyncMock,
                          return_value=("回答", [])) as search:
            await ai.AICog.ai.callback(ai.AICog(None), ctx, prompt="質問")
        # 履歴判定は DeepAI の通常 chat、本回答は Web検索経路 (DeepAI tools)。
        self.assertEqual(judge_chat.await_count, 1)
        self.assertEqual(search.await_count, 1)
        self.assertEqual(search.await_args.kwargs["model"], "deepaicode::muse-ember")
        embed = ctx.reply.await_args.kwargs["embed"]
        self.assertEqual(embed.description, "回答")
        self.assertIn("DeepAI Code", embed.footer.text)

    async def test_ai_bare_saved_model_falls_back_to_deepai_default(self):
        # 接頭辞なしの保存値（旧プロバイダーのモデル ID）は DeepAI 既定へ寄せる。
        ai = load_cog("ai")
        ctx = make_ctx()
        with patch.object(ai.ai_preferences, "get_model", return_value="gemma-4-26b"), \
             patch.object(ai.ai_deepai_code, "api_key", return_value="key"), \
             patch.object(ai.ai_deepai_code, "chat", new_callable=AsyncMock,
                          return_value='{"history": false}'), \
             patch.object(ai.ai_web_search, "answer_with_web_search", new_callable=AsyncMock,
                          return_value=("回答", [])) as search:
            await ai.AICog.ai.callback(ai.AICog(None), ctx, prompt="質問")
        self.assertEqual(search.await_args.kwargs["model"], "deepaicode::muse-ember")

    async def test_general_picker_has_one_auto_model(self):
        general = load_cog("general")
        with patch.object(general.ai_preferences, "ensure_loaded", new_callable=AsyncMock), \
             patch.object(general.ai_preferences, "get_model", return_value=None), \
             patch.object(general.ai_provider_router, "enabled", return_value=True), \
             patch.object(general.ai_provider_router, "logical_model", return_value="same-model"), \
             patch.object(general.ai_provider_router, "fetch_kiosapi_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_provider_router, "fetch_apinex_free_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_provider_router, "fetch_numes_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_deepai_code, "model_choices", new_callable=AsyncMock,
                          return_value=[{"id": "deepaicode::muse-ember",
                                         "name": "DeepAI Code · Muse Ember"}]), \
             patch.object(general.ai_omnirush, "model_choices", return_value=[]):
            view = await general.AIDefaultView.create(123)
        self.assertEqual(view.select.model_ids, {"ai/auto", "deepaicode::muse-ember"})
        self.assertTrue(any(option.default and option.value == "deepaicode::muse-ember"
                            for option in view.select.options))

    async def test_ai_uses_selected_omnirush_cli_model(self):
        ai = load_cog("ai")
        ctx = make_ctx()
        with patch.object(ai.ai_preferences, "get_model", return_value="omnirush::gpt-6-sol"), \
             patch.object(ai.ai_preferences, "get_reasoning_effort", return_value="medium"), \
             patch.object(ai.ai_omnirush, "chat", new_callable=AsyncMock,
                          return_value="OmniRushの回答") as omnirush_chat:
            await ai.AICog.ai.callback(ai.AICog(None), ctx, prompt="質問")
        # 履歴判定 (ask_plain) + 本回答の2回。await_args は本回答 (最後) の呼び出し。
        self.assertEqual(omnirush_chat.await_count, 2)
        call = omnirush_chat.await_args
        self.assertEqual(call.args[0], "omnirush::gpt-6-sol")
        self.assertIn(ai.ai_latex.SYSTEM_HINT, call.args[1])
        self.assertIn("質問", call.args[1])
        self.assertEqual(call.kwargs["reasoning_effort"], "medium")
        embed = ctx.reply.await_args.kwargs["embed"]
        self.assertEqual(embed.description, "OmniRushの回答")
        self.assertIn("OmniRush CLI", embed.footer.text)

    async def test_general_picker_adds_only_official_omnirush_models_when_cli_exists(self):
        general = load_cog("general")
        with patch.object(general.ai_preferences, "ensure_loaded", new_callable=AsyncMock), \
             patch.object(general.ai_preferences, "get_model", return_value=None), \
             patch.object(general.ai_provider_router, "enabled", return_value=False), \
             patch.object(general.ai_provider_router, "fetch_kiosapi_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_provider_router, "fetch_apinex_free_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_provider_router, "fetch_numes_models", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_deepai_code, "model_choices", new_callable=AsyncMock,
                          return_value=[]), \
             patch.object(general.ai_omnirush, "cli_path", return_value="/fake/omnirush"):
            view = await general.AIDefaultView.create(123)
        self.assertEqual(view.select.model_ids, {
            "omnirush::gpt-6-astra", "omnirush::gpt-6.1-sol", "omnirush::gpt-6-sol",
        })
