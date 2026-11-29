import types
import unittest

from core.general.ai_chat.cog import (
    ConversationStore,
    classify_message,
    strip_bot_mention,
    trim_history,
    Conversation,
)

BOT_ID = 999
OWNER_ID = 111
OTHER_ID = 222
CHANNEL_ID = 555


def make_user(user_id, bot=False):
    return types.SimpleNamespace(id=user_id, bot=bot)


def make_message(content="", author=None, mentions=None, reference_id=None,
                 message_id=1, channel_id=CHANNEL_ID):
    reference = None
    if reference_id is not None:
        reference = types.SimpleNamespace(message_id=reference_id)
    channel = types.SimpleNamespace(id=channel_id)
    return types.SimpleNamespace(
        id=message_id,
        content=content,
        author=author or make_user(OWNER_ID),
        mentions=mentions or [],
        reference=reference,
        channel=channel,
        guild=types.SimpleNamespace(id=777),
    )


class ClassifyMessageTest(unittest.TestCase):
    def setUp(self):
        self.bot_user = make_user(BOT_ID, bot=True)
        self.store = ConversationStore()

    def test_plain_mention_starts_conversation(self):
        message = make_message(
            content=f"<@{BOT_ID}> こんにちは",
            mentions=[self.bot_user],
        )
        self.assertEqual(classify_message(message, self.bot_user, self.store), "start")

    def test_nickname_mention_starts_conversation(self):
        message = make_message(
            content=f"<@!{BOT_ID}> こんにちは",
            mentions=[self.bot_user],
        )
        self.assertEqual(classify_message(message, self.bot_user, self.store), "start")

    def test_mention_without_text_does_not_start(self):
        message = make_message(content=f"<@{BOT_ID}>", mentions=[self.bot_user])
        self.assertIsNone(classify_message(message, self.bot_user, self.store))

    def test_no_mention_does_not_start(self):
        message = make_message(content="こんにちは")
        self.assertIsNone(classify_message(message, self.bot_user, self.store))

    def test_reply_to_conversation_continues(self):
        conversation = self.store.start(10, OWNER_ID, CHANNEL_ID)
        self.store.bind(11, conversation)
        message = make_message(content="続きを教えて", reference_id=11, message_id=12)
        self.assertEqual(classify_message(message, self.bot_user, self.store), "continue")

    def test_casual_reply_to_bot_output_does_not_start(self):
        # コマンド出力などへの何気ない返信は、返信 ping でメンションが
        # 含まれていても恣意的な呼びかけとみなさず開始しない。
        message = make_message(
            content=f"<@{BOT_ID}> なるほど",
            mentions=[self.bot_user],
            reference_id=424242,
        )
        self.assertIsNone(classify_message(message, self.bot_user, self.store))

    def test_reply_by_another_user_does_not_continue(self):
        conversation = self.store.start(10, OWNER_ID, CHANNEL_ID)
        self.store.bind(11, conversation)
        message = make_message(
            content="割り込み",
            author=make_user(OTHER_ID),
            reference_id=11,
            message_id=12,
        )
        self.assertIsNone(classify_message(message, self.bot_user, self.store))

    def test_bot_authored_message_is_ignored(self):
        message = make_message(
            content=f"<@{BOT_ID}> こんにちは",
            author=make_user(333, bot=True),
            mentions=[self.bot_user],
        )
        self.assertIsNone(classify_message(message, self.bot_user, self.store))

    def test_expired_conversation_does_not_continue(self):
        now = [1000.0]
        store = ConversationStore(ttl_seconds=60, clock=lambda: now[0])
        conversation = store.start(10, OWNER_ID, CHANNEL_ID)
        store.bind(11, conversation)
        now[0] += 61
        message = make_message(content="続き", reference_id=11, message_id=12)
        self.assertIsNone(classify_message(message, self.bot_user, store))


class StripMentionTest(unittest.TestCase):
    def test_strips_mention_and_collapses_spaces(self):
        self.assertEqual(
            strip_bot_mention(f"<@{BOT_ID}>  これ  何？", BOT_ID),
            "これ 何？",
        )


class TrimHistoryTest(unittest.TestCase):
    def test_trims_by_count(self):
        conversation = Conversation(owner_id=OWNER_ID, channel_id=CHANNEL_ID)
        conversation.messages = [
            {"role": "user", "content": str(i)} for i in range(50)
        ]
        trim_history(conversation)
        self.assertLessEqual(len(conversation.messages), 40)
        self.assertEqual(conversation.messages[-1]["content"], "49")

    def test_trims_by_chars(self):
        conversation = Conversation(owner_id=OWNER_ID, channel_id=CHANNEL_ID)
        conversation.messages = [
            {"role": "user", "content": "x" * 10_000} for _ in range(4)
        ]
        trim_history(conversation)
        total = sum(len(m["content"]) for m in conversation.messages)
        self.assertLessEqual(total, 24_000)


if __name__ == "__main__":
    unittest.main()
