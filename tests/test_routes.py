"""Exercise Telegram commands and buttons through the actual dispatcher."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiogram import Bot, Dispatcher
from aiogram.methods import GetChatMember, SendMessage, SendPhoto
from aiogram.types import (
    ChatMemberBanned,
    ChatMemberLeft,
    ChatMemberMember,
    ChatMemberRestricted,
    Update,
    User,
)

from bot import handlers
from database import requests as game
from database.base import base_run

ADMIN = 100
PLAYER = 200
GROUP = -10012345
NAME = "Лена & Коля"


class RouterTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.dispatcher = Dispatcher()
        cls.dispatcher.include_router(handlers.router)

    async def asyncSetUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        db_path = str(Path(directory) / "game.sqlite3")
        self.enterContext(patch.dict(os.environ, BOT_DB_PATH=db_path))
        self.enterContext(patch.object(handlers, "ADMIN_ID", ADMIN))
        self.enterContext(patch.object(handlers, "WHITELIST", {GROUP, ADMIN}))
        self.api = AsyncMock(side_effect=self.telegram_reply)
        self.bot = Bot(token="1:offline", session=self.api)
        self.member_type = ChatMemberMember
        self.is_member = False
        await base_run()

    def telegram_reply(self, bot, method, **kwargs):
        if isinstance(method, GetChatMember):
            player = User(id=method.user_id, first_name=NAME, is_bot=False)
            return self.member_type.model_construct(
                user=player, is_member=self.is_member
            )
        return True

    def make_message(self, user_id, chat_id, text):
        chat_type = "supergroup" if chat_id < 0 else "private"
        return {
            "message_id": 1,
            "date": 1700000000,
            "text": text,
            "chat": {"id": chat_id, "type": chat_type, "title": "Группа"},
            "from": {"id": user_id, "is_bot": False, "first_name": NAME},
        }

    async def send_update(self, **payload):
        update = Update.model_validate(
            {"update_id": 1, **payload}, context={"bot": self.bot}
        )
        self.api.reset_mock()
        await self.dispatcher.feed_update(self.bot, update)
        return [call.args[1] for call in self.api.await_args_list]

    async def command(self, text, player=PLAYER, chat=GROUP):
        message = self.make_message(player, chat, text)
        return await self.send_update(message=message)

    async def callback(self, data, player=PLAYER, owner=PLAYER, chat=GROUP):
        message = self.make_message(self.bot.id, chat, "Кнопки")
        message["from"]["is_bot"] = True
        message["reply_to_message"] = self.make_message(owner, chat, "/level")
        query = {
            "id": "123",
            "chat_instance": "offline",
            "data": data,
            "from": {"id": player, "is_bot": False, "first_name": NAME},
            "message": message,
        }
        return await self.send_update(callback_query=query)

    async def test_commands_display_stats_rankings_and_activity(self):
        for command in ["/start", "/me", "/top"]:
            with self.subTest(command=command):
                calls = await self.command(command)
                replies = [c.text for c in calls if isinstance(c, SendMessage)]
                self.assertEqual(len(replies), 1)
                self.assertIn("Лена &amp; Коля", replies[0])
        calls = await self.command("/dig")
        self.assertTrue(any(isinstance(c, SendPhoto) for c in calls))
        calls = await self.command("/ride")
        self.assertTrue(any(isinstance(c, SendMessage) for c in calls))
        self.assertFalse(any(isinstance(c, SendPhoto) for c in calls))

    async def test_game_is_restricted_to_members_in_allowed_chats(self):
        for command, chat, status in (
            ("/top", GROUP - 1, ChatMemberMember),
            ("/level", PLAYER, ChatMemberMember),
            ("/promo TEST", GROUP, ChatMemberLeft),
            ("/me", GROUP, ChatMemberBanned),
            ("/me", GROUP, ChatMemberRestricted),
        ):
            with self.subTest(command=command):
                self.member_type = status
                await self.command(command, chat=chat)
                self.assertFalse(await game.all_chats_ids())
        self.is_member = True
        self.member_type = ChatMemberRestricted
        await self.command("/me")
        self.assertEqual(await game.all_chats_ids(), [GROUP])

    async def test_event_and_promo_management_require_admin(self):
        await self.command("/add_promo BONUS 2 10", player=ADMIN)
        await self.command("/delete_all_promo")
        calls = await self.command("/promo BONUS")
        self.assertTrue(any(isinstance(c, SendMessage) for c in calls))
        self.assertEqual((await game.get_user_data(PLAYER))["xp_total"], 10)
        before = await game.get_event_data_for_admin()
        await self.callback("event_start")
        self.assertEqual(await game.get_event_data_for_admin(), before)
        await self.callback("event_name", player=ADMIN)
        await self.command("Вечер игры", player=ADMIN)
        await self.command("Произвольный текст", player=ADMIN)
        event = await game.get_event_data_for_admin()
        self.assertEqual(event["name"], "Вечер игры")
        calls = await self.callback("event_start", player=ADMIN)
        broadcasts = [
            c
            for c in calls
            if isinstance(c, SendMessage) and not c.reply_parameters
        ]
        self.assertEqual([msg.chat_id for msg in broadcasts], [GROUP])
        calls = await self.callback("event_start", player=ADMIN)
        self.assertFalse(
            any(
                isinstance(c, SendMessage) and not c.reply_parameters
                for c in calls
            )
        )

    async def test_level_button_checks_its_owner_and_subscription(self):
        with patch.object(game, "level_up", new_callable=AsyncMock) as promote:
            await self.callback("level_up", owner=PLAYER + 1)
            self.member_type = ChatMemberLeft
            await self.callback("level_up")
            promote.assert_not_awaited()
