"""Exercise Telegram commands and buttons through the actual dispatcher."""

import os
import tempfile
import unittest
from collections import OrderedDict
from contextlib import chdir
from datetime import datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiogram import Bot, Dispatcher
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.methods import (
    AnswerCallbackQuery,
    AnswerPreCheckoutQuery,
    EditMessageCaption,
    EditMessageMedia,
    EditMessageText,
    GetChat,
    GetChatMember,
    SendInvoice,
    SendMessage,
    SendPhoto,
    SendRichMessage,
    SetMyCommands,
)
from aiogram.types import (
    BufferedInputFile,
    ChatFullInfo,
    ChatMemberBanned,
    ChatMemberLeft,
    ChatMemberMember,
    ChatMemberRestricted,
    FSInputFile,
    Message,
    PhotoSize,
    Update,
    User,
)
from PIL import Image

from bot import commands, config, handlers, media, parades as parade_ui, shop
from bot import sponsors as sponsor_ui
from bot.test_access import AdminOnly
from bot.media import jpeg_bytes, telegram_photo
from database import activity, purchases, sponsors
from database import requests as game
from database.base import base_run
from telegram_catalog.objects import ABANDONMENTS, ROOFS, SHELTERS, TRAINS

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
        self.enterContext(patch.object(handlers, "ADMIN_IDS", (ADMIN,)))
        self.enterContext(patch.object(shop, "PAYMENT_SUPPORT_ID", ADMIN))
        self.enterContext(patch.object(sponsor_ui, "_subscriptions", OrderedDict()))
        self.enterContext(patch.object(media, "_file_ids", OrderedDict()))
        self.download_photo = self.enterContext(
            patch.object(media, "download_catalog_photo",
                         new_callable=AsyncMock, return_value=None)
        )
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

    async def callback(
        self, data, player=PLAYER, owner=PLAYER, chat=GROUP, *, photo=False
    ):
        message = self.make_message(self.bot.id, chat, "Кнопки")
        message["from"]["is_bot"] = True
        if photo:
            del message["text"]
            message["photo"] = [{
                "file_id": "test-photo", "file_unique_id": "unique",
                "width": 100, "height": 100,
            }]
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
        for command in ["/start", "/me"]:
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

    async def test_parade_buttons_join_and_start(self):
        private = await self.command("/parad", ADMIN, ADMIN)
        self.assertIn("в группе", next(c.text for c in private if isinstance(c, SendMessage)))
        calls = await self.command("/parad")
        lobby = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertIn("1/15", lobby.caption)
        join = lobby.reply_markup.inline_keyboard[0][0]
        self.assertEqual(join.text, "Пойти на парад")

        calls = await self.callback(join.callback_data, player=PLAYER + 1, photo=True)
        updated = next(c for c in calls if isinstance(c, EditMessageCaption))
        self.assertIn("2/15", updated.caption)
        base_risk = next(line for line in lobby.caption.splitlines() if "Риск неудачи" in line)
        self.assertIn(base_risk, updated.caption)
        start = updated.reply_markup.inline_keyboard[1][0].callback_data
        calls = await self.callback(start, player=PLAYER + 1, photo=True)
        self.assertIn("организатор", next(
            c.text for c in calls if isinstance(c, AnswerCallbackQuery)
        ))
        with patch("database.parades.time", return_value=2000):
            calls = await self.callback(start, photo=True)
        running = next(c for c in calls if isinstance(c, EditMessageCaption))
        self.assertIn("Парад идёт", running.caption)
        self.assertIsNone(running.reply_markup)
        self.api.reset_mock()
        with patch("database.parades.time", return_value=2299):
            await parade_ui.finish_due(self.bot)
            self.api.assert_not_awaited()
            for player in (PLAYER, PLAYER + 1):
                self.assertEqual((await game.get_user_data(player))["xp_total"], 0)
            late = await self.callback(join.callback_data, player=PLAYER + 2, photo=True)
            self.assertIn("уже идёт", next(c.text for c in late if isinstance(c, AnswerCallbackQuery)))
        with patch("database.parades.time", return_value=2300), patch(
            "database.parades.randrange", return_value=99
        ):
            await parade_ui.finish_due(self.bot)
            await parade_ui.finish_due(self.bot)
        replies = [c.args[1] for c in self.api.await_args_list if isinstance(c.args[1], SendMessage)]
        self.assertEqual(len(replies), 1)
        self.assertIn("+20 очков", replies[0].text)
        for player in (PLAYER, PLAYER + 1):
            self.assertEqual((await game.get_user_data(player))["xp_total"], 20)

    async def test_missing_legacy_shelter_photo_and_existing_text_card(self):
        from database.base import transaction

        @transaction(write=True)
        def legacy_shelter(connection):
            for category in ("dig", "ride", "roof", "stalk"):
                connection.execute(f"UPDATE objects_{category} SET min_level=10")
            connection.execute(
                "INSERT INTO objects_dig (name, prim, xp, min_level, last_level, photo) "
                "VALUES ('Старое убежище без фото', 60, 20, 0, 9, '')"
            )

        await legacy_shelter()
        calls = await self.command("/parad")
        lobby = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertIn("Старое убежище без фото", lobby.caption)
        self.assertTrue(lobby.caption.endswith(media.CATEGORY_PHOTO_NOTE))
        self.assertEqual(lobby.photo.filename, "photo_1140230_0.jpg")
        join = lobby.reply_markup.inline_keyboard[0][0]
        calls = await self.callback(join.callback_data, player=PLAYER + 1)
        edit = next(c for c in calls if isinstance(c, EditMessageMedia))
        self.assertEqual(edit.media.media.filename, lobby.photo.filename)
        self.assertTrue(edit.media.caption.endswith(media.CATEGORY_PHOTO_NOTE))
        self.assertIn("2/15", edit.media.caption)
        self.download_photo.assert_not_awaited()

    async def test_parade_roster_leave_and_owner_cancel(self):
        def buttons(method):
            return {b.text: b.callback_data for row in method.reply_markup.inline_keyboard for b in row}

        msg = self.make_message(PLAYER, GROUP, "/parad")
        msg["from"]["username"] = "organizer"
        calls = await self.send_update(message=msg)
        card = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertIn("Организатор: <b>@organizer</b>", card.caption)
        keys = buttons(card)
        calls = await self.callback(keys["Пойти на парад"], player=PLAYER + 1, photo=True)
        joined = next(c for c in calls if isinstance(c, EditMessageCaption))
        self.assertIn("Состав: Лена &amp; Коля", joined.caption)
        calls = await self.callback(keys["Отменить парад"], player=PLAYER + 1, photo=True)
        self.assertIn("только организатор", next(c.text for c in calls if isinstance(c, AnswerCallbackQuery)))
        calls = await self.callback(keys["Выйти"], player=PLAYER, photo=True)
        self.assertIn("Ты организатор", next(c.text for c in calls if isinstance(c, AnswerCallbackQuery)))
        calls = await self.callback(keys["Выйти"], player=PLAYER + 1, photo=True)
        left = next(c for c in calls if isinstance(c, EditMessageCaption))
        self.assertIn("1/15", left.caption)
        self.assertNotIn("Лена", left.caption)
        self.assertNotIn("Начать парад", buttons(left))
        await self.callback(keys["Пойти на парад"], player=PLAYER + 1, photo=True)
        calls = await self.callback(keys["Отменить парад"], photo=True)
        closed = next(c for c in calls if isinstance(c, EditMessageCaption))
        self.assertIn("Организатор отменил парад", closed.caption)
        self.assertIsNone(closed.reply_markup)
        for player in (PLAYER, PLAYER + 1):
            self.assertEqual((await game.get_user_data(player))["xp_total"], 0)
            calls = await self.command("/parad", player, chat=GROUP - player)
            self.assertTrue(any(isinstance(c, SendPhoto) for c in calls))

    async def test_admin_only_mode_checks_actual_sender_before_game(self):
        middleware = AdminOnly((ADMIN, ADMIN + 1))
        manager = self.dispatcher.update.outer_middleware
        manager.register(middleware)
        self.addCleanup(manager.unregister, middleware)
        for chat in (GROUP, PLAYER):
            self.assertEqual(await self.command("/start", chat=chat), [])
        masked = self.make_message(ADMIN, GROUP, "/parad")
        masked["sender_chat"] = masked["chat"]
        self.assertEqual(await self.send_update(message=masked), [])
        calls = await self.command("/parad", ADMIN)
        card = next(c for c in calls if isinstance(c, SendPhoto))
        join = card.reply_markup.inline_keyboard[0][0].callback_data
        denied = await self.callback(join, owner=ADMIN)
        self.assertEqual(len(denied), 1)
        self.assertIsInstance(denied[0], AnswerCallbackQuery)
        self.assertTrue(denied[0].show_alert)
        query = {
            "id": "test", "from": self.make_message(PLAYER, GROUP, "")["from"],
            "currency": "XTR", "total_amount": 1, "invoice_payload": "test",
        }
        denied = await self.send_update(pre_checkout_query=query)
        self.assertIsInstance(denied[0], AnswerPreCheckoutQuery)
        self.assertFalse(denied[0].ok)
        self.assertIsNone(await game.get_user_data(PLAYER))
        joined = await self.callback(join, player=ADMIN + 1, owner=ADMIN)
        self.assertIn("2/15", next(c.media.caption for c in joined if isinstance(c, EditMessageMedia)))
        self.assertEqual((await activity.summary())["users"]["total"], 2)

    async def test_bundled_photos_can_be_uploaded_from_any_directory(self):
        items = ROOFS + TRAINS + SHELTERS + ABANDONMENTS
        counts = await game.collection_counts(PLAYER)
        self.assertEqual(sum(total for _, total in counts.values()), 177)
        files = [r["photo"] for r in items]
        self.assertEqual(len(files), 177)
        with tempfile.TemporaryDirectory() as workdir, chdir(workdir):
            for filename in files:
                with self.subTest(filename=filename):
                    image = telegram_photo(filename)
                    self.assertIsInstance(image, FSInputFile)
                    chunks = [chunk async for chunk in image.read(self.bot)]
                    with Image.open(BytesIO(b"".join(chunks))) as img:
                        self.assertEqual(img.format, "JPEG")
                        img.load()
        self.assertIsNone(telegram_photo("photos/../main.py"))

    async def test_remote_photo_is_uploaded_as_jpeg(self):
        source = BytesIO()
        with Image.new("RGB", (1920, 960), "orange") as picture:
            picture.save(source, "WEBP")
        jpeg = jpeg_bytes(source.getvalue())
        with Image.open(BytesIO(jpeg)) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (1600, 800)))
        self.download_photo.return_value = BufferedInputFile(jpeg, "photo.jpg")
        self.enterContext(patch.object(game, "play_action", return_value={
            "photo": "https://cdn.spbguru.ru/custom.jpg", "name": "Новая электричка",
            "xp": 1, "prim": False, "new": False,
        }))
        calls = await self.command("/ride")
        photo = next(call for call in calls if isinstance(call, SendPhoto))
        self.assertIsInstance(photo.photo, BufferedInputFile)
        self.assertEqual(photo.photo.data, jpeg)
        self.download_photo.assert_awaited_once()

    async def test_outings_reuse_uploaded_photo_and_retry_if_id_is_invalid(self):
        self.enterContext(patch.object(game, "play_action", return_value={
            "photo": "https://cdn.spbguru.ru/custom.jpg", "name": "ЭП2Д", "xp": 1,
            "prim": False, "new": False,
        }))

        def send_picture(bot, method, **kwargs):
            if isinstance(method, SendPhoto):
                return Message.model_construct(photo=[PhotoSize(
                    file_id="cached-photo", file_unique_id="unique",
                    width=100, height=100,
                )])
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = send_picture
        self.download_photo.return_value = BufferedInputFile(b"jpeg", "photo.jpg")
        await self.command("/ride")
        calls = await self.command("/ride", PLAYER + 1)
        photo = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertEqual(photo.photo, "cached-photo")
        self.download_photo.assert_awaited_once()

        def reject_cached_id(bot, method, **kwargs):
            if isinstance(method, SendPhoto) and method.photo == "cached-photo":
                raise TelegramBadRequest(method, "Invalid file identifier")
            return send_picture(bot, method, **kwargs)

        self.api.side_effect = reject_cached_id
        calls = await self.command("/ride", PLAYER + 2)
        photos = [c.photo for c in calls if isinstance(c, SendPhoto)]
        self.assertEqual(len(photos), 2)
        self.assertIsInstance(photos[1], BufferedInputFile)
        self.assertEqual(self.download_photo.await_count, 2)

    async def test_bundled_roof_photo_caption_omits_credit_line(self):
        def find_begovoy(roofs, target):
            return next(roof for roof in roofs if roof["name"] == "ЖК Дом на Беговой")

        with patch.object(game, "_select_roof", side_effect=find_begovoy):
            calls = await self.command("/roof")
        photo = next(call for call in calls if isinstance(call, SendPhoto))
        self.assertIn("ЖК Дом на Беговой", photo.caption)
        self.assertNotIn("<a ", photo.caption)
        self.assertNotIn("📷", photo.caption)

    async def test_vokzal_roof_uploads_the_bundled_photo(self):
        def find_vokzal(roofs, target):
            return next(roof for roof in roofs if roof["name"] == "Vokzal 1853")

        with patch.object(game, "_select_roof", side_effect=find_vokzal):
            calls = await self.command("/roof")
        photo = next(call for call in calls if isinstance(call, SendPhoto))
        self.assertIsInstance(photo.photo, FSInputFile)
        self.assertEqual(photo.photo.filename, "vokzal_1853.jpg")
        self.assertIn("Vokzal 1853", photo.caption)
        self.assertIn("Никонико962", photo.caption)
        self.download_photo.assert_not_awaited()

    async def test_invalid_custom_id_uses_same_object_bundled_photo(self):
        def reject_id(bot, method, **kwargs):
            if isinstance(method, SendPhoto) and method.photo == "expired":
                raise TelegramBadRequest(method, "Invalid file identifier")
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = reject_id
        with patch.object(game, "play_action", return_value={
            "photo": "expired", "name": "Vokzal 1853", "xp": 12,
            "prim": False, "new": False,
        }):
            with self.assertLogs("bot.media", level="WARNING"):
                calls = await self.command("/roof")
        files = [c.photo for c in calls if isinstance(c, SendPhoto)]
        self.assertEqual(files[1].filename, "vokzal_1853.jpg")
        self.assertFalse(any(isinstance(c, SendMessage) for c in calls))

    async def test_timer_publishes_to_original_photo_without_new_update(self):
        def reply(bot, method, **kwargs):
            if isinstance(method, SendPhoto):
                return Message.model_construct(
                    message_id=145, caption=method.caption, photo=[PhotoSize(
                        file_id="photo", file_unique_id="unique", width=10, height=10,
                    )],
                )
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = reply
        with patch("database.parades.time", return_value=1000):
            message = self.make_message(PLAYER, GROUP, "/parad")
            message["from"]["username"] = "organizer"
            calls = await self.send_update(message=message)
            card = next(c for c in calls if isinstance(c, SendPhoto))
            await self.callback(card.reply_markup.inline_keyboard[0][0].callback_data,
                                player=PLAYER + 1, photo=True)
        await base_run()
        self.api.reset_mock()
        with patch("database.parades.time", return_value=4599):
            await parade_ui.finish_due(self.bot)
            self.api.assert_not_awaited()
        with patch("database.parades.time", return_value=4600):
            await parade_ui.finish_due(self.bot)
            await parade_ui.finish_due(self.bot)
        self.api.assert_awaited_once()
        edit = self.api.await_args.args[1]
        self.assertIsInstance(edit, EditMessageCaption)
        self.assertEqual((edit.chat_id, edit.message_id), (GROUP, 145))
        self.assertIsNone(edit.reply_markup)
        self.assertIn("Парад идёт", edit.caption)
        await base_run()
        self.api.reset_mock()
        with patch("database.parades.time", return_value=4899):
            await parade_ui.finish_due(self.bot)
            self.api.assert_not_awaited()
        with patch("database.parades.time", return_value=4900):
            await parade_ui.finish_due(self.bot)
            await parade_ui.finish_due(self.bot)
        edited, sent = (call.args[1] for call in self.api.await_args_list)
        self.assertIsInstance(edited, EditMessageCaption)
        self.assertIsInstance(sent, SendMessage)
        self.assertEqual((sent.chat_id, sent.reply_parameters.message_id), (GROUP, 145))
        self.assertIn(f'<a href="tg://user?id={PLAYER}">@organizer</a>', sent.text)
        self.assertIn(f'<a href="tg://user?id={PLAYER + 1}">Лена &amp; Коля</a>', sent.text)


    async def test_rejected_photo_keeps_reward_and_sends_result(self):
        def reject_photo(bot, method, **kwargs):
            if isinstance(method, SendPhoto):
                raise TelegramBadRequest(method, "Photo unavailable")
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = reject_photo
        with self.assertLogs("bot.media", level="WARNING"):
            calls = await self.command("/dig")
        reply = next(c for c in calls if isinstance(c, SendMessage))
        self.assertIn("Новый объект в коллекции", reply.text)
        self.assertIn("1/", reply.text)
        stats = await game.get_user_data(PLAYER)
        self.assertNotEqual(stats["xp_dig"], 0)

    async def test_game_is_restricted_to_channel_members(self):
        for command, chat, status in (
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

    async def test_new_group_opens_after_required_channel_subscription(self):
        group_id = GROUP - 1
        self.member_type = ChatMemberLeft
        calls = await self.command("/roof", ADMIN, group_id)
        check = next(call for call in calls if isinstance(call, GetChatMember))
        self.assertEqual(check.chat_id, -1005849676806)
        self.assertEqual(check.user_id, ADMIN)
        reply = next(call for call in calls if isinstance(call, SendMessage))
        button = reply.reply_markup.inline_keyboard[0][0]
        self.assertEqual(button.text, "Канал разработчиков")
        self.assertEqual(button.url, "https://t.me/Mdbotchanel")
        recheck = reply.reply_markup.inline_keyboard[-1][0].callback_data
        self.assertIsNone(await game.get_user_data(ADMIN))
        self.assertEqual(await game.all_chats_ids(), [])

        self.member_type = ChatMemberMember
        calls = await self.callback(recheck, PLAYER, chat=group_id)
        self.assertFalse(any(isinstance(c, GetChatMember) for c in calls))
        calls = await self.callback(recheck, ADMIN, chat=group_id)
        answer = next(c for c in calls if isinstance(c, AnswerCallbackQuery))
        self.assertIn("Подписка подтверждена", answer.text)
        calls = await self.command("/roof", ADMIN, group_id)
        self.assertFalse(any(isinstance(c, GetChatMember) for c in calls))
        stats = await game.get_user_data(ADMIN)
        self.assertGreater(stats["last_laz_time"], 0)
        self.assertEqual(await game.all_chats_ids(), [group_id])

    async def test_actions_continue_if_channel_check_fails(self):
        for offset, error in enumerate(
            (TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError)
        ):
            player_id = PLAYER + offset

            def unavailable(bot, method, *, failure=error, **kwargs):
                if isinstance(method, GetChatMember):
                    raise failure(method, "Channel unavailable")
                return self.telegram_reply(bot, method, **kwargs)

            self.api.side_effect = unavailable
            with self.subTest(error=error.__name__):
                with self.assertLogs("bot.sponsors", level="WARNING"):
                    calls = await self.command("/roof", player_id)
                self.assertTrue(any(isinstance(c, SendPhoto) for c in calls))
                stats = await game.get_user_data(player_id)
                self.assertGreater(stats["last_laz_time"], 0)

    async def test_actions_require_group_even_for_admin(self):
        for player in (PLAYER, ADMIN):
            for command in ("/roof", "/stalk", "/dig", "/ride"):
                with self.subTest(player=player, command=command):
                    calls = await self.command(command, player, player)
                    self.assertEqual(len(calls), 1)
                    self.assertIsInstance(calls[0], SendMessage)
                    self.assertIn("групповом чате", calls[0].text)
            self.assertIsNone(await game.get_user_data(player))
        self.assertEqual(await game.all_chats_ids(), [])

        for chat_type, player in (("group", PLAYER), ("supergroup", ADMIN)):
            message = self.make_message(player, GROUP, "/roof")
            message["chat"]["type"] = chat_type
            await self.send_update(message=message)
            stats = await game.get_user_data(player)
            self.assertGreater(stats["last_laz_time"], 0)

    async def test_sponsors_are_editable_and_checked_independently(self):
        sponsor_id = -1001234567890
        calls = await self.callback("sponsors:add:0", player=ADMIN, chat=ADMIN)
        methods = next(c for c in calls if isinstance(c, SendMessage))
        use_id = methods.reply_markup.inline_keyboard[1][0].callback_data
        await self.callback(use_id, player=ADMIN, chat=ADMIN)
        await self.command(str(sponsor_id), ADMIN, ADMIN)
        await self.command("https://t.me/+only_example", ADMIN, ADMIN)
        calls = await self.command("Наш спонсор", ADMIN, ADMIN)
        preview = next(c for c in calls if isinstance(c, SendMessage))
        save = preview.reply_markup.inline_keyboard[0][0].callback_data
        await self.callback(save)
        self.assertEqual(await sponsors.list_channels(), [])
        await self.callback(save, player=ADMIN, chat=ADMIN)
        self.assertEqual(await sponsors.list_channels(), [
            (sponsor_id, "Наш спонсор", "https://t.me/+only_example"),
        ])

        def verify(bot, method, **kwargs):
            if isinstance(method, GetChatMember):
                if method.chat_id != sponsor_id:
                    raise TelegramBadRequest(method, "Channel unavailable")
                return ChatMemberLeft.model_construct(
                    user=User(id=PLAYER, first_name=NAME, is_bot=False)
                )
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = verify
        with self.assertLogs("bot.sponsors", level="WARNING"):
            calls = await self.command("/roof")
        notice = next(c for c in calls if isinstance(c, SendMessage))
        self.assertEqual(notice.reply_markup.inline_keyboard[0][0].text,
                         "Наш спонсор")
        self.assertIsNone(await game.get_user_data(PLAYER))
        await self.callback(f"sponsors:remove:{sponsor_id}")
        self.assertEqual(len(await sponsors.list_channels()), 1)
        await self.callback(f"sponsors:remove:{sponsor_id}", player=ADMIN,
                            chat=ADMIN)
        self.assertEqual(await sponsors.list_channels(), [])

    async def test_public_sponsor_can_be_selected_by_username(self):
        sponsor_id = -1001234567890

        def find_channel(bot, method, **kwargs):
            if isinstance(method, GetChat):
                self.assertEqual(method.chat_id, "@our_sponsor")
                return ChatFullInfo.model_construct(
                    id=sponsor_id, type="channel", title="Наш спонсор",
                    username="Our_Sponsor",
                )
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = find_channel
        await self.callback("sponsors:public:0", player=ADMIN, chat=ADMIN)
        calls = await self.command("https://t.me/our_sponsor", ADMIN, ADMIN)
        preview = next(c for c in calls if isinstance(c, SendMessage))
        save = preview.reply_markup.inline_keyboard[0][0].callback_data
        self.assertIn("Наш спонсор", preview.text)
        await self.callback(save, player=ADMIN, chat=ADMIN)
        self.assertEqual(await sponsors.list_channels(), [
            (sponsor_id, "Наш спонсор", "https://t.me/Our_Sponsor"),
        ])

    async def test_menus_are_installed_with_admin_only_in_private_scope(self):
        admins = (ADMIN, ADMIN + 1)
        with patch.object(commands, "ADMIN_IDS", admins):
            await commands.register_commands(self.bot)
        menus = [call.args[1] for call in self.api.await_args_list]
        self.assertTrue(all(isinstance(menu, SetMyCommands) for menu in menus))
        for language in ("", "ru"):
            scopes = [menu.scope.type for menu in menus
                      if menu.language_code == language]
            self.assertEqual(scopes, [
                "default", "all_group_chats", "all_chat_administrators",
                "all_private_chats", "chat", "chat",
            ])
        for menu in menus:
            names = [entry.command for entry in menu.commands]
            self.assertEqual("parad" in names, menu.scope.type in (
                "default", "all_group_chats", "all_chat_administrators",
            ))
            self.assertIn("buy", names)
            self.assertEqual("admin" in names, menu.scope.type == "chat")
            if menu.scope.type == "chat":
                self.assertIn(menu.scope.chat_id, admins)
                self.assertNotIn("roof", names)
            elif menu.scope.type != "all_private_chats":
                self.assertIn("collection", names)
                self.assertIn("roof", names)

    async def test_admin_list_grants_panel_access_to_both_accounts(self):
        other = ADMIN + 1
        with patch.dict(os.environ, BOT_ADMIN_ID=f"{ADMIN}, {other}, {ADMIN}"):
            admins = config._read_admin_ids()
        self.assertEqual(admins, (ADMIN, other))
        with patch.object(handlers, "ADMIN_IDS", admins):
            for user in admins:
                calls = await self.command("/admin", user, user)
                self.assertTrue(any(isinstance(c, SendMessage) for c in calls))
                calls = await self.callback("admin_version", user, chat=user)
                self.assertIn("Версия бота", calls[0].text)
            self.assertEqual(await self.command("/admin", PLAYER, PLAYER), [])

    async def test_stars_invoice_and_successful_payment(self):
        calls = await self.command("/start shop", PLAYER, PLAYER)
        overview = next(c for c in calls if isinstance(c, SendMessage))
        self.assertEqual(len(overview.reply_markup.inline_keyboard), 6)
        backpack = overview.reply_markup.inline_keyboard[1][0]
        self.assertIn("Рюкзак", backpack.text)
        calls = await self.callback(
            backpack.callback_data, PLAYER, chat=PLAYER
        )
        offer = next(c for c in calls if isinstance(c, SendMessage))
        confirm = offer.reply_markup.inline_keyboard[0][0].callback_data
        calls = await self.callback(confirm, PLAYER, chat=PLAYER)
        invoice = next(c for c in calls if isinstance(c, SendInvoice))
        self.assertEqual(invoice.currency, "XTR")
        self.assertEqual(invoice.prices[0].amount, 10)

        sender = {"id": PLAYER, "first_name": NAME, "is_bot": False}
        query = {"id": "checkout", "from": sender, "currency": "XTR",
                 "invoice_payload": invoice.payload, "total_amount": 11}
        calls = await self.send_update(pre_checkout_query=query)
        answer = next(
            c for c in calls if isinstance(c, AnswerPreCheckoutQuery)
        )
        self.assertFalse(answer.ok)
        query["total_amount"] = 10
        calls = await self.send_update(pre_checkout_query=query)
        answer = next(
            c for c in calls if isinstance(c, AnswerPreCheckoutQuery)
        )
        self.assertTrue(answer.ok)
        self.assertEqual(await purchases.get_active_items(PLAYER), {})

        message = self.make_message(PLAYER, PLAYER, "")
        del message["text"]
        payment = {"currency": "XTR", "total_amount": 10,
                   "invoice_payload": invoice.payload,
                   "telegram_payment_charge_id": "test-charge",
                   "provider_payment_charge_id": ""}
        message["successful_payment"] = payment
        await self.send_update(message=message)
        active = await purchases.get_active_items(PLAYER)
        self.assertIn("backpack", active)
        await self.send_update(message=message)
        self.assertEqual(await purchases.get_active_items(PLAYER), active)

        del message["successful_payment"]
        message["refunded_payment"] = payment
        await self.send_update(message=message)
        self.assertEqual(await purchases.get_active_items(PLAYER), {})

    async def test_admin_discount_changes_price_and_preserves_issued_invoice(self):
        calls = await self.callback("shop_discount:backpack", PLAYER, chat=PLAYER)
        self.assertTrue(calls[0].show_alert)
        await self.command("50", PLAYER, PLAYER)
        self.assertEqual(await purchases.get_discounts(), {})

        calls = await self.callback("shop_discount:", ADMIN, chat=ADMIN)
        panel = next(c for c in calls if isinstance(c, SendMessage))
        backpack = panel.reply_markup.inline_keyboard[1][0]
        await self.callback(backpack.callback_data, ADMIN, chat=ADMIN)
        await self.command("100", ADMIN, ADMIN)
        self.assertEqual(await purchases.get_discounts(), {})
        await self.command("50", ADMIN, ADMIN)
        await base_run()
        self.assertEqual(await purchases.get_discounts(), {"backpack": 50})

        calls = await self.command("/buy", PLAYER, PLAYER)
        overview = next(c for c in calls if isinstance(c, SendMessage))
        self.assertIn("10 → 5 ⭐", overview.reply_markup.inline_keyboard[1][0].text)
        calls = await self.callback("shop:view:backpack", PLAYER, chat=PLAYER)
        offer = next(c for c in calls if isinstance(c, SendMessage))
        confirm = offer.reply_markup.inline_keyboard[0][0].callback_data
        calls = await self.callback(confirm, PLAYER, chat=PLAYER)
        invoice = next(c for c in calls if isinstance(c, SendInvoice))
        self.assertEqual(invoice.prices[0].amount, 5)

        await self.callback(backpack.callback_data, ADMIN, chat=ADMIN)
        await self.command("0", ADMIN, ADMIN)
        self.assertEqual(await purchases.get_discounts(), {})
        calls = await self.callback(confirm, PLAYER, chat=PLAYER)
        self.assertFalse(any(isinstance(c, SendInvoice) for c in calls))
        self.assertIn("Цена изменилась", calls[0].text)
        self.assertTrue(await purchases.approve_checkout(
            invoice.payload, PLAYER, "XTR", 5, "old-price",
        ))
        self.assertEqual(await purchases.settle_order(
            invoice.payload, PLAYER, "XTR", 5, "discounted-charge",
        ), "backpack")

    async def test_old_admin_commands_are_removed(self):
        for command in (
            "/event", "/object", "/add_promo BONUS 2 10",
            "/delete_all_promo", "/version", "/cancel",
        ):
            with self.subTest(command=command):
                self.assertEqual(await self.command(command, ADMIN, ADMIN),
                                 [])

    async def test_admin_menu_and_promo_wizard(self):
        self.assertEqual(await self.command("/admin"), [])
        calls = await self.command("/admin", ADMIN, ADMIN)
        reply = next(c for c in calls if isinstance(c, SendMessage))
        menu = reply.reply_markup
        buttons = {button.callback_data for row in menu.inline_keyboard
                   for button in row}
        self.assertEqual(buttons, {"admin_promos", "event_parameters",
                                   "admin_objects", "admin_version",
                                   "sponsors:list:0", "admin_summary",
                                   "shop_discount:", "admin_announcement"})
        calls = await self.callback("admin_promos", player=ADMIN, chat=ADMIN)
        self.assertTrue(any(isinstance(c, EditMessageText) for c in calls))

        await self.callback("promo_new", player=ADMIN, chat=ADMIN)
        await self.command("два слова", ADMIN, ADMIN)
        await self.command("SALE&GO", ADMIN, ADMIN)
        await self.command("0", ADMIN, ADMIN)
        await self.callback("promo_limit_10", player=ADMIN, chat=ADMIN)
        calls = await self.callback("promo_xp_50", player=ADMIN, chat=ADMIN)
        preview = next(c for c in calls if isinstance(c, SendMessage))
        self.assertIn("SALE&amp;GO", preview.text)
        self.assertIn("Активаций: 10", preview.text)
        save = preview.reply_markup.inline_keyboard[0][0].callback_data
        with patch.object(game, "add_promo", wraps=game.add_promo) as add:
            await self.callback(save, player=PLAYER)
            add.assert_not_awaited()
            calls = await self.callback(save, player=ADMIN, chat=ADMIN)
            result = next(c for c in calls if isinstance(c, EditMessageText))
            self.assertIn("🎟 Добавлен код <b>SALE&amp;GO</b>", result.text)
            self.assertIn("👥 Активаций: 10\n🎯 Даёт очков: 50", result.text)
            self.assertIn("<code>/promo SALE&amp;GO</code>", result.text)
            await self.callback(save, player=ADMIN, chat=ADMIN)
            add.assert_awaited_once_with("SALE&GO", 50, 10)
        await self.command("/promo SALE&GO")
        self.assertEqual((await game.get_user_data(PLAYER))["xp_total"], 50)

    async def test_announcement_only_once_to_groups_at_confirmation_time(self):
        for chat in (GROUP, GROUP - 1, ADMIN, PLAYER):
            await game.chat_register(chat, "Чат")
        denied = await self.callback("admin_announcement", PLAYER)
        self.assertEqual(denied[0].text, "Только для администратора")
        await self.callback("admin_announcement", ADMIN, chat=ADMIN)
        body = "Всем привет! 🏙\nУсловия <5 & >2"
        with patch("bot.announcements.datetime") as clock:
            clock.now.side_effect = [
                datetime(2026, 12, 31, 23, 59), datetime(2027, 1, 1, 0, 3),
            ]
            calls = await self.command(body, ADMIN, ADMIN)
            self.assertEqual(len(calls), 1)
            preview = calls[0]
            self.assertEqual(preview.chat_id, ADMIN)
            self.assertIn("📢 Объявление от 31.12.2026 23:59\n" + body, preview.text)
            code = preview.reply_markup.inline_keyboard[0][0].callback_data
            denied = await self.callback(code, PLAYER, chat=ADMIN)
            self.assertEqual(denied[0].text, "Только для администратора")
            calls = await self.callback(code, ADMIN, chat=ADMIN)
            clock.now.assert_called_with(config.MOSCOW)
        messages = [c for c in calls if isinstance(c, SendMessage)]
        self.assertCountEqual([c.chat_id for c in messages], [GROUP, GROUP - 1])
        for msg in messages:
            self.assertEqual(msg.text, "📢 Объявление от 01.01.2027 00:03\n" + body)
            self.assertIsNone(msg.parse_mode)
            self.assertIsNone(msg.reply_markup)
        result = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("Успешных отправок: 2", result.text)
        self.assertIn("Не удалось отправить: 0", result.text)
        repeat = await self.callback(code, ADMIN, chat=ADMIN)
        self.assertEqual(len(repeat), 1)
        self.assertIn("устарел", repeat[0].text)

    async def test_announcement_validation_edit_cancel_and_ownership(self):
        await game.chat_register(GROUP, "Чат")
        await self.callback("admin_announcement", ADMIN)
        for text in ("   ", "а" * 4001):
            calls = await self.command(text, ADMIN)
            self.assertIn("4000", calls[0].text)
        preview = (await self.command("Черновик", ADMIN))[0]
        send, actions = preview.reply_markup.inline_keyboard
        old_code = send[0].callback_data
        with patch.object(handlers, "ADMIN_IDS", (ADMIN, PLAYER)):
            other = await self.callback(old_code, PLAYER)
            self.assertIn("устарел", other[0].text)
        await self.callback(actions[0].callback_data, ADMIN)
        updated = (await self.command("Вторая версия", ADMIN))[0]
        self.assertIn("Вторая версия", updated.text)
        send, actions = updated.reply_markup.inline_keyboard
        self.assertIn("устарел", (await self.callback(old_code, ADMIN))[0].text)
        await self.callback(actions[1].callback_data, ADMIN)
        calls = await self.callback(send[0].callback_data, ADMIN)
        self.assertEqual(len(calls), 1)
        self.assertIn("устарел", calls[0].text)

    async def test_announcement_retries_and_continues_after_failure(self):
        for chat in (GROUP, GROUP - 1, GROUP - 2):
            await game.chat_register(chat, "Чат")
        await self.callback("admin_announcement", ADMIN, chat=ADMIN)
        preview = (await self.command("Текст", ADMIN, ADMIN))[0]
        code = preview.reply_markup.inline_keyboard[0][0].callback_data
        attempts = []

        def respond(bot, method, **kwargs):
            if isinstance(method, SendMessage):
                attempts.append(method.chat_id)
                if method.chat_id == GROUP - 2:
                    raise TelegramForbiddenError(method, "Forbidden")
                if method.chat_id == GROUP and attempts.count(GROUP) == 1:
                    raise TelegramRetryAfter(method, "Retry", retry_after=0)
            return self.telegram_reply(bot, method, **kwargs)

        self.api.side_effect = respond
        calls = await self.callback(code, ADMIN, chat=ADMIN)
        self.assertCountEqual(attempts, [GROUP - 2, GROUP - 1, GROUP, GROUP])
        result = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("Успешных отправок: 2", result.text)
        self.assertIn("Не удалось отправить: 1", result.text)

    async def test_promo_delete_requires_current_admin_confirmation(self):
        await game.add_promo("KEEP", 5, 1)
        calls = await self.callback("promo_delete", player=ADMIN, chat=ADMIN)
        prompt = next(c for c in calls if isinstance(c, SendMessage))
        old = prompt.reply_markup.inline_keyboard[0][0].callback_data
        await self.callback("admin_promos", player=ADMIN, chat=ADMIN)
        calls = await self.callback("promo_delete", player=ADMIN, chat=ADMIN)
        prompt = next(c for c in calls if isinstance(c, SendMessage))
        new = prompt.reply_markup.inline_keyboard[0][0].callback_data
        with patch.object(game, "delete_all_promo",
                          wraps=game.delete_all_promo) as delete:
            await self.callback(new, player=PLAYER)
            await self.callback(old, player=ADMIN, chat=ADMIN)
            delete.assert_not_awaited()
            await self.callback(new, player=ADMIN, chat=ADMIN)
            await self.callback(new, player=ADMIN, chat=ADMIN)
            delete.assert_awaited_once()
        calls = await self.command("/promo KEEP")
        self.assertTrue(any("не существует" in c.text for c in calls
                            if isinstance(c, SendMessage)))

    async def test_event_and_promo_management_require_admin(self):
        await game.add_promo("BONUS", xp=10, activations=2)
        await self.callback("promo_delete")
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

    async def test_version_is_available_only_to_admin(self):
        expected = "Версия бота: 1.1b"
        calls = await self.command("/admin", player=ADMIN)
        reply = next(c for c in calls if isinstance(c, SendMessage))
        panel = reply.reply_markup
        buttons = [button for row in panel.inline_keyboard for button in row]
        self.assertIn(
            "admin_version", [button.callback_data for button in buttons]
        )

        calls = await self.callback("admin_version", player=ADMIN)
        self.assertEqual(
            [c.text for c in calls if isinstance(c, AnswerCallbackQuery)],
            [expected],
        )
        calls = await self.callback("admin_version")
        self.assertEqual(
            [c.text for c in calls if isinstance(c, AnswerCallbackQuery)],
            ["Только для администратора"],
        )

    async def test_admin_summary_counts_recent_interactions(self):
        now = 1_800_000_000
        old_group, new_group = GROUP - 1, GROUP - 2
        with patch.object(activity, "time", return_value=now - activity.DAY - 1):
            await self.command("/start", PLAYER, GROUP)
            await self.command("/start", PLAYER + 1, old_group)
        with patch.object(activity, "time", return_value=now):
            await self.command("обычное сообщение", PLAYER + 2, old_group)
            await self.command("/me", PLAYER, new_group)
            await self.callback("top:global:1", player=PLAYER, chat=GROUP)
            await self.command("/terms", PLAYER + 3, PLAYER + 3)
            calls = await self.callback("admin_summary", ADMIN, chat=ADMIN)
        summary = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("Всего: 4\nАктивных: 3\nНовых: 2", summary.text)
        self.assertIn("Всего: 3\nАктивных: 2\nНовых: 1", summary.text)
        calls = await self.callback("admin_summary")
        self.assertFalse(any(isinstance(c, EditMessageText) for c in calls))

    async def test_collection_buttons_paginate_for_the_owner(self):
        calls = await self.command("/collection")
        overview = next(c for c in calls if isinstance(c, SendMessage))
        buttons = [row[0] for row in overview.reply_markup.inline_keyboard]
        self.assertEqual(len(buttons), 4)
        roofs = next(button for button in buttons if "Крыши" in button.text)
        self.assertIn("0/107", roofs.text)

        calls = await self.callback(roofs.callback_data, player=PLAYER + 1)
        self.assertEqual(len(calls), 1)
        self.assertIsInstance(calls[0], AnswerCallbackQuery)
        self.assertTrue(calls[0].show_alert)

        calls = await self.callback(roofs.callback_data)
        first = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("страница 1", first.text)
        self.assertIn("❌", first.text)
        self.assertNotIn("⬜", first.text)
        forward = first.reply_markup.inline_keyboard[0][0]
        self.assertIn("Дальше", forward.text)

        calls = await self.callback(forward.callback_data)
        second = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("страница 2", second.text)
        back = second.reply_markup.inline_keyboard[-1][0]
        self.assertEqual(back.text, "К коллекции")

        calls = await self.callback(back.callback_data)
        overview_again = next(
            c for c in calls if isinstance(c, EditMessageText)
        )
        self.assertEqual(overview_again.reply_markup, overview.reply_markup)

    async def test_collection_chat_top_and_progress(self):
        calls = await self.command("/dig")
        photo = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertIn("Новый объект в коллекции", photo.caption)
        self.assertIn("вылазка", photo.caption)
        self.assertFalse(any(line.endswith(".") for line in photo.caption.splitlines()))
        calls = await self.command("/collection dig")
        self.assertTrue(any("✅" in c.text for c in calls
                            if isinstance(c, SendMessage)))
        calls = await self.command("/top chat")
        self.assertTrue(any("Лена &amp; Коля" in c.rich_message.html for c in calls
                            if isinstance(c, SendRichMessage)))
        calls = await self.command("/level")
        reply = next(c.text for c in calls if isinstance(c, SendMessage))
        self.assertIn("0/100", reply)
        self.assertIn("осталось 100", reply)
        self.assertIn("/roof", reply)

    async def test_top_buttons_switch_between_global_and_chat_rankings(self):
        await self.command("/dig")
        calls = await self.command("/top")
        global_top = next(c for c in calls if isinstance(c, SendRichMessage))
        table = global_top.rich_message.html
        self.assertIn("<table bordered striped>", table)
        self.assertIn("<th>№</th><th>Имя</th><th>Очки</th><th>Уровень</th>", table)
        next_page = global_top.reply_markup.inline_keyboard[-1][-1].callback_data
        calls = await self.callback(next_page)
        roof = next(c.rich_message.html for c in calls if isinstance(c, EditMessageText))
        self.assertIn("Топ-3 по крышам", roof)
        self.assertIn("Уровень</th>", roof)
        chat_button = global_top.reply_markup.inline_keyboard[0][0]
        self.assertEqual(chat_button.text, "Топ чата")

        calls = await self.callback(chat_button.callback_data)
        chat_top = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertIn("Топ-10 этого чата", chat_top.rich_message.html)
        self.assertIn("Лена &amp; Коля", chat_top.rich_message.html)
        back = chat_top.reply_markup.inline_keyboard[0][0]
        calls = await self.callback(back.callback_data)
        returned = next(c for c in calls if isinstance(c, EditMessageText))
        self.assertEqual(returned.rich_message, global_top.rich_message)
        self.assertEqual(returned.reply_markup, global_top.reply_markup)

        self.member_type = ChatMemberLeft
        with patch.object(sponsor_ui, "monotonic", return_value=float("inf")):
            calls = await self.callback(chat_button.callback_data)
        self.assertFalse(any(isinstance(c, EditMessageText) for c in calls))
        calls = await self.callback(chat_button.callback_data, ADMIN,
                                    chat=ADMIN)
        self.assertFalse(any(isinstance(c, EditMessageText) for c in calls))

    async def test_object_editor_preview_confirm_and_cancel(self):
        calls = await self.callback("admin_objects")
        self.assertIsInstance(calls[0], AnswerCallbackQuery)
        self.assertTrue(calls[0].show_alert)
        name = "1 Башня"
        calls = await self.callback("admin_objects", player=ADMIN)
        categories = next(c for c in calls if isinstance(c, SendMessage))
        roofs = categories.reply_markup.inline_keyboard[0][0].callback_data
        calls = await self.callback(roofs, player=ADMIN)
        catalog = next(c for c in calls if isinstance(c, SendMessage))
        self.assertTrue(any("Дальше" in button.text
                            for row in catalog.reply_markup.inline_keyboard
                            for button in row))
        new = catalog.reply_markup.inline_keyboard[-2][0].callback_data
        await self.callback(new, player=ADMIN)
        await self.command(name, player=ADMIN)
        await self.command("20 120 0 4", player=ADMIN)
        self.assertIsNone(await game.get_object("roof", name))
        await self.command("20 30 0 4", player=ADMIN)
        message = self.make_message(ADMIN, GROUP, "")
        del message["text"]
        message["photo"] = [{
            "file_id": "test-photo", "file_unique_id": "unique",
            "width": 100, "height": 100,
        }]
        calls = await self.send_update(message=message)
        preview = next(c for c in calls if isinstance(c, SendPhoto))
        code = preview.reply_markup.inline_keyboard[0][0].callback_data
        self.assertEqual(preview.photo, "test-photo")
        self.assertIn("20", preview.caption)
        await self.callback(code, player=PLAYER)
        self.assertIsNone(await game.get_object("roof", name))
        calls = await self.callback(code, player=ADMIN)
        catalog = next(c for c in calls if isinstance(c, SendMessage))
        edit = catalog.reply_markup.inline_keyboard[0][0]
        self.assertEqual(edit.text, name)
        obj = await game.get_object("roof", name)
        self.assertEqual((obj["xp"], obj["photo"]), (20, "test-photo"))
        calls = await self.command("/collection roof")
        collection = next(c for c in calls if isinstance(c, SendMessage))
        self.assertIn(f"❌ {name}", collection.text)
        await self.callback(edit.callback_data, player=ADMIN)
        calls = await self.command("25 40 1 5", player=ADMIN)
        photo_prompt = next(c for c in calls if isinstance(c, SendMessage))
        keep = photo_prompt.reply_markup.inline_keyboard[0][0].callback_data
        calls = await self.callback(keep, player=ADMIN)
        preview = next(c for c in calls if isinstance(c, SendPhoto))
        new_code = preview.reply_markup.inline_keyboard[0][0].callback_data
        await self.callback(code, player=ADMIN)
        self.assertEqual(await game.get_object("roof", name), obj)
        cancel = preview.reply_markup.inline_keyboard[1][0]
        self.assertEqual(cancel.text, "Отмена")
        calls = await self.callback(cancel.callback_data, ADMIN, photo=True)
        self.assertTrue(any("Панель администратора" in c.text for c in calls
                            if isinstance(c, SendMessage)))
        await self.callback(new_code, player=ADMIN)
        self.assertEqual(await game.get_object("roof", name), obj)

    async def test_inline_type_parameters_and_rename(self):
        def find(calls, label):
            return next(
                button.callback_data
                for call in calls if getattr(call, "reply_markup", None)
                for row in call.reply_markup.inline_keyboard for button in row
                if label in button.text
            )

        calls = await self.callback("admin_objects", ADMIN)
        calls = await self.callback(find(calls, "Поезда"), ADMIN)
        calls = await self.callback(find(calls, "Дальше"), ADMIN)
        self.assertIn("Страница 2", next(
            c.text for c in calls if isinstance(c, EditMessageText)
        ))
        await self.callback(find(calls, "Найти объект"), ADMIN)
        calls = await self.command("ВРОр", ADMIN)
        calls = await self.callback(find(calls, "Аврора"), ADMIN)
        old = await game.get_object("ride", "Аврора")
        for category in ("roof", "ride", "stalk", "dig"):
            self.assertTrue(find(calls, "/" + category))
        change = find(calls, "/dig")
        calls = await self.callback(change, ADMIN)
        stale = await self.callback(change, ADMIN)
        self.assertIn("устарела", stale[0].text)
        calls = await self.callback(find(calls, "Награда"), ADMIN)
        calls = await self.callback(find(calls, "+10"), ADMIN)
        calls = await self.callback(find(calls, "Готово"), ADMIN)
        await self.callback(find(calls, "Риск"), ADMIN)
        invalid = await self.command("101", ADMIN)
        self.assertIn("от 0 до 100", invalid[0].text)
        calls = await self.command("32", ADMIN)
        await self.callback(find(calls, "Название"), ADMIN)
        calls = await self.command("А & Б", ADMIN)
        calls = await self.callback(find(calls, "Предпросмотр"), ADMIN)
        photo = next(c for c in calls if isinstance(c, SendPhoto))
        self.assertIn("А &amp; Б", photo.caption)
        self.assertIn("/dig", photo.caption)
        initial = find(calls, "Сохранить")
        calls = await self.callback(find(calls, "Изменить"), ADMIN, photo=True)
        calls = await self.callback(find(calls, "Предпросмотр"), ADMIN)
        await self.callback(initial, ADMIN, photo=True)
        self.assertEqual(await game.get_object("ride", "Аврора"), old)
        await self.callback(find(calls, "Сохранить"), ADMIN, photo=True)
        await base_run()
        self.assertIsNone(await game.get_object("ride", "Аврора"))
        self.assertEqual(
            await game.get_object("dig", "А & Б"),
            dict(old, xp=old["xp"] + 10, prim=32, name="А & Б"),
        )

    async def test_level_button_checks_its_owner_and_subscription(self):
        with patch.object(game, "level_up", new_callable=AsyncMock) as promote:
            await self.callback("level_up", owner=PLAYER + 1)
            self.member_type = ChatMemberLeft
            await self.callback("level_up")
            promote.assert_not_awaited()
