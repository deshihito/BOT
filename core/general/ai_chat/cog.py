"""メンションで始まり、返信で続く会話AI。

開始の条件は「返信ではないメッセージに Bot への @ が文言内に含まれること」
だけとする。@ は書いた人の意思で付けられるものなので、これを恣意的な
呼びかけとみなす。逆に、コマンドの出力などへなんとなく付けられる返信は
恣意的とはみなさない。そのため返信は、進行中の会話チェーンへの返信
である場合に限り継続として扱い、それ以外の返信では新規に開始しない。

生成は DeepAI Code ルートの claude-haiku-5-5（Theos を消費しない
unmetered モデル）に固定する。max_tokens は推論トークンに本文が
食われて空返信になる事故を避けるため大きく取る（上限であり消費量では
ないため、通常の応答が長くなることはない）。
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import discord
from discord.ext import commands

from core.general.ai import ai_deepai_code

logger = logging.getLogger(__name__)

MODEL_ID = "deepaicode::claude-haiku-5-5"
MAX_TOKENS = 100_000
SYSTEM_PROMPT = (
    "あなたはDiscordサーバーで動くBot「AGO」の会話AIです。"
    "ユーザーの言葉に、日本語で自然に、簡潔に答えてください。"
    "自分がどのモデルやサービスで動いているかには触れないでください。"
)
CONVERSATION_TTL_SECONDS = 30 * 60
MAX_HISTORY_MESSAGES = 40
MAX_HISTORY_CHARS = 24_000
MAX_CONCURRENT_GENERATIONS = 3
FAILURE_MESSAGE = "ごめん、今は答えられなかった。少し待ってからもう一度話しかけて。"


def _enabled() -> bool:
    return os.getenv("AI_CHAT_ENABLED", "true").strip().lower() not in {
        "0", "false", "no", "off",
    }


def strip_bot_mention(content: str, bot_id: int) -> str:
    """文言内の Bot メンションを取り除いた本文を返す。"""
    text = re.sub(rf"<@!?{bot_id}>", "", content or "")
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Conversation:
    owner_id: int
    channel_id: int
    messages: list[dict[str, str]] = field(default_factory=list)
    last_active: float = 0.0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ConversationStore:
    """メッセージIDから会話を引くための、プロセス内だけの対応表。

    会話の全メッセージ（開始メッセージと Bot の各返信）のIDを同じ
    Conversation へ結び付ける。Bot 再起動で消えるのは仕様とする。
    """

    def __init__(
        self,
        ttl_seconds: float = CONVERSATION_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._by_message: dict[int, Conversation] = {}
        self._ttl_seconds = ttl_seconds
        self._clock = clock

    def get(self, message_id: int) -> Conversation | None:
        conversation = self._by_message.get(message_id)
        if conversation is None:
            return None
        if self._clock() - conversation.last_active > self._ttl_seconds:
            self._forget(conversation)
            return None
        return conversation

    def bind(self, message_id: int, conversation: Conversation) -> None:
        self._by_message[message_id] = conversation
        conversation.last_active = self._clock()

    def start(self, root_message_id: int, owner_id: int, channel_id: int) -> Conversation:
        conversation = Conversation(owner_id=owner_id, channel_id=channel_id)
        self.bind(root_message_id, conversation)
        return conversation

    def _forget(self, conversation: Conversation) -> None:
        stale = [mid for mid, conv in self._by_message.items() if conv is conversation]
        for message_id in stale:
            del self._by_message[message_id]


def trim_history(conversation: Conversation) -> None:
    """履歴の件数と総文字数を上限内に保つ（古い順に落とす）。"""
    messages = conversation.messages
    while len(messages) > MAX_HISTORY_MESSAGES:
        messages.pop(0)
    total = sum(len(message["content"]) for message in messages)
    while messages and total > MAX_HISTORY_CHARS:
        total -= len(messages[0]["content"])
        messages.pop(0)


def classify_message(message: Any, bot_user: Any, store: ConversationStore) -> str | None:
    """メッセージへの反応種別を返す。"start" / "continue" / None。

    返信は会話チェーンへのものだけを "continue" とし、それ以外の返信は
    メンションが含まれていても開始しない（コマンド出力への何気ない返信を
    恣意的な呼びかけと誤認しないため）。
    """
    if bot_user is None:
        return None
    author = getattr(message, "author", None)
    if author is None or getattr(author, "bot", False) or author.id == bot_user.id:
        return None
    reference = getattr(message, "reference", None)
    if reference is not None and getattr(reference, "message_id", None) is not None:
        conversation = store.get(reference.message_id)
        if conversation is None:
            return None
        if conversation.channel_id != message.channel.id:
            return None
        if conversation.owner_id != author.id:
            return None
        return "continue"
    content = getattr(message, "content", "") or ""
    if f"<@{bot_user.id}>" not in content and f"<@!{bot_user.id}>" not in content:
        return None
    if bot_user not in (getattr(message, "mentions", None) or []):
        return None
    if not strip_bot_mention(content, bot_user.id):
        return None
    return "start"


class AIChatCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.store = ConversationStore()
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not _enabled() or not getattr(message, "guild", None):
            return
        bot_user = self.bot.user
        kind = classify_message(message, bot_user, self.store)
        if kind is None:
            return
        prompt = strip_bot_mention(message.content or "", bot_user.id)
        if not prompt:
            return
        if kind == "start":
            conversation = self.store.start(message.id, message.author.id, message.channel.id)
        else:
            conversation = self.store.get(message.reference.message_id)
            if conversation is None:
                return
            self.store.bind(message.id, conversation)
        async with conversation.lock:
            conversation.messages.append({"role": "user", "content": prompt})
            trim_history(conversation)
            payload = [{"role": "system", "content": SYSTEM_PROMPT}, *conversation.messages]
            try:
                async with self._semaphore:
                    async with message.channel.typing():
                        answer = await ai_deepai_code.chat(
                            MODEL_ID, payload, max_tokens=MAX_TOKENS,
                        )
            except ai_deepai_code.DeepAICodeError:
                conversation.messages.pop()
                logger.warning("AI会話: 生成に失敗しました", exc_info=True)
                await message.reply(FAILURE_MESSAGE, mention_author=False)
                return
            conversation.messages.append({"role": "assistant", "content": answer})
            trim_history(conversation)
            sent = await message.reply(answer[:2000], mention_author=False)
            self.store.bind(sent.id, conversation)


async def setup(bot: commands.Bot):
    await bot.add_cog(AIChatCog(bot))
