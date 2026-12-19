"""Regression tests for game state and the upgrade from the original schema."""

import asyncio
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from database import base, parades, purchases
from database import requests as game
from database.base import base_run
from telegram_catalog.objects import (
    BEGOVOY_PHOTO, BELART_PHOTO, EP2D_PHOTO, VOKZAL_1853_PHOTO,
)


class GameTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "game.sqlite3"
        self.enterContext(patch.dict(os.environ, BOT_DB_PATH=str(self.path)))

    def execute(self, query, *parameters):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            return conn.execute(query, parameters).fetchall()

    async def finish_running(self, running):
        self.assertIsNone(running.result_xp)
        with patch.object(parades, "time", return_value=running.result_at):
            result = await parades.finish_due(running.id)
        return result[0]

    async def test_parade_fills_once_with_concurrent_joins(self):
        await base_run()
        await game.user_register(1, "Автор")
        for table in base.OBJECT_TABLES.values():
            self.execute(f"UPDATE {table} SET prim = 75")
        lobby = await parades.create(-10, 5, 1)
        self.assertEqual(lobby.base_risk, 75)
        table = base.OBJECT_TABLES[lobby.category]
        self.execute(f"UPDATE {table} SET prim = 1 WHERE name = ?", lobby.object_name)
        self.assertEqual(lobby, await parades.create(-10, 5, 1))

        async def press(user, action="join", chat=-10):
            return await parades.participate(lobby.id, chat, user, str(user), action)

        self.assertIsNone((await press(2, chat=-11))[0])
        self.assertIsNone((await press(1, "start"))[0].result_xp)
        self.assertEqual((await press(1))[0].members, [1])
        for player in range(2, 15):
            joined, _ = await press(player)
            self.assertEqual(joined.risk, min(90, 75 + 3 * (player - 2)))
            self.assertEqual((joined.reward, joined.penalty), (10 * player, 5 * player))
        await base_run()
        results = await asyncio.gather(press(15), press(16), press(15))
        self.assertTrue(all(result.result_xp is None for result, _ in results))
        with patch.object(parades, "randrange", return_value=0) as roll:
            running, _ = await press(1, "start")
            repeated, _ = await press(1, "start")
            self.assertEqual(repeated.result_at, running.result_at)
            roll.assert_not_called()
            final = await self.finish_running(running)
            roll.assert_called_once_with(100)
        self.assertEqual((len(final.members), final.risk, final.result_xp), (15, 90, -75))
        await press(1, "start")
        self.assertEqual(self.execute("SELECT COUNT(*) FROM users"), [(15,)])
        self.assertEqual(
            self.execute(f"SELECT DISTINCT xp_total, xp_{final.category} FROM users"),
            [(-75, -75)],
        )
        self.assertEqual(self.execute(
            "SELECT COUNT(*) FROM chat_scores WHERE chat_id = -10 AND xp = -75"
        ), [(15,)])
        self.assertEqual(self.execute(
            "SELECT COUNT(*) FROM discoveries WHERE name = ?", lobby.object_name
        ), [(15,)])

    async def test_four_hour_parade_cooldown_for_all_players_across_chats(self):
        await base_run()
        for player in (1, 2, 3):
            await game.user_register(player, str(player))
        with patch.object(parades, "time", return_value=1000):
            first = await parades.create(-10, 1, 1)
            other = await parades.create(-20, 1, 3)
            joined = await asyncio.gather(*(
                parades.participate(p.id, chat, 2, "Игрок", "join")
                for p, chat in ((first, -10), (other, -20))
            ))
            self.assertEqual(sum(p is not None for p, _ in joined), 1)
            if joined[1][0]:
                first, other = other, first
            owner = first.members[0]
            chat = -10 if owner == 1 else -20
            other_chat = -20 if owner == 1 else -10
            self.assertIsInstance(await parades.create(-30, 2, 2), str)
        with patch.object(parades, "time", return_value=1200):
            await parades.participate(first.id, chat, owner, str(owner), "start")
            self.assertIsInstance(await parades.create(-30, 2, owner), str)
        with patch.object(parades, "time", return_value=1500):
            for player in (owner, 2):
                self.assertIn("4 ч 0 мин 0 с", await parades.create(-30, 2, player))
                _, notice = await parades.participate(other.id, other_chat, player, "", "join")
                self.assertIn("4 ч 0 мин 0 с", notice)
        await base_run()
        with patch.object(parades, "time", return_value=15899):
            self.assertIn("0 ч 0 мин 1 с", await parades.create(-30, 2, 2))
        with patch.object(parades, "time", return_value=15900):
            next_parade = await parades.create(-30, 2, 2)
            result, _ = await parades.participate(next_parade.id, -30, owner, "Автор", "join")
            self.assertEqual(result.members, [2, owner])

    async def test_parade_cooldown_after_delayed_autostart_or_cancellation(self):
        await base_run()
        for player in (1, 2, 3):
            await game.user_register(player, str(player))
        with patch.object(parades, "time", return_value=100):
            first = await parades.create(-10, 1, 1)
            await parades.participate(first.id, -10, 2, "Второй", "join")
            await parades.create(-20, 1, 3)
        with patch.object(parades, "time", return_value=7300):
            self.assertIn("3 ч 5 мин 0 с", await parades.create(-30, 10, 1))
            self.assertIsInstance(await parades.create(-30, 11, 3), parades.Parade)

    async def test_deadline_rejects_late_join_and_cancels_solo(self):
        await base_run()
        await game.user_register(1, "Автор")
        with patch.object(parades, "time", return_value=200):
            parade = await parades.create(-10, 1, 1)
        self.assertEqual(parade.deadline, 3800)
        with patch.object(parades, "time", return_value=3800):
            await asyncio.gather(
                parades.participate(parade.id, -10, 2, "Второй", "join"),
                parades.finish_due(parade.id),
            )
        state = await parades.create(-10, 1, 1)
        self.assertEqual((state.result_xp, state.members), (0, [1]))
        self.assertEqual((await game.get_user_data(1))["xp_total"], 0)
        self.assertIsNone(await game.get_user_data(2))

    async def test_legacy_parade_uses_catalog_risk_and_caps_roll(self):
        self.execute(
            "CREATE TABLE parades (id INTEGER PRIMARY KEY, chat_id INTEGER, "
            "command_id INTEGER, category TEXT, object_name TEXT, members TEXT, "
            "result_xp INTEGER, UNIQUE(chat_id, command_id))"
        )
        self.execute(
            "INSERT INTO parades VALUES (1, -10, 5, 'ride', 'ЭП2Д', '[1]', NULL)"
        )
        self.execute(
            "CREATE TABLE objects_ride (name TEXT PRIMARY KEY, prim INTEGER, "
            "xp INTEGER, last_level INTEGER, photo TEXT)"
        )
        self.execute("INSERT INTO objects_ride VALUES ('ЭП2Д', 99, 50, 5, '')")
        await base_run()
        await game.user_register(1, "Автор")
        self.execute("UPDATE objects_ride SET prim = 0")
        await base_run()
        lobby, _ = await parades.participate(1, -10, 2, "Второй", "join")
        self.assertEqual((lobby.base_risk, lobby.risk), (99, 90))
        with patch.object(parades, "randrange", return_value=90):
            running, _ = await parades.participate(1, -10, 1, "Автор", "start")
            final = await self.finish_running(running)
        self.assertEqual(final.result_xp, 20)

    async def test_test_database_is_separate_from_existing_game(self):
        await base_run()
        await game.user_register(1, "Игрок")
        base.use_test_database()
        await base_run()
        self.assertIsNone(await game.get_user_data(1))
        await game.user_register(2, "Тестировщик")
        self.assertEqual(self.execute("SELECT tg_id FROM users"), [(1,)])
        with self.assertRaises(SystemExit):
            base.use_test_database()

    async def test_photo_migration_replaces_old_catalog_links(self):
        await base_run()
        self.execute(
            "UPDATE objects_ride SET photo = ? WHERE name = ?",
            base.LEGACY_EP2D_PHOTO, "ЭП2Д",
        )
        self.execute(
            "UPDATE objects_roof SET photo = ? WHERE name = ?",
            "https://www.bsn.ru/img/uploads/big/81/"
            "81c7bf99c2bf191d73e2d258ff8905f6.jpg", "ЖК «БелАрт»",
        )
        await base_run()
        train = await game.get_object("ride", "ЭП2Д")
        self.assertEqual(train["photo"], EP2D_PHOTO)
        belart = await game.get_object("roof", "ЖК «БелАрт»")
        self.assertEqual(belart["photo"], BELART_PHOTO)

    async def test_begovoy_photo_migration_preserves_card_edits(self):
        name = "ЖК Дом на Беговой"
        await base_run()
        original = await game.get_object("roof", name)
        for photo in (
            "https://www.realty.ru/images/objects/original/novostroyka/"
            "jk_dom_na_begovoy_korp_3_horoshevskoe_sh_12_16_vl_2-20-385/"
            "1_Qsaa%20(4).jpg",
            "https://www.kvartiravmoskve.ru/imagecache/"
            "5798a5fb4225fd2f231c6bf63f9f557c.jpg",
            "uploaded-file-id",
            "",
        ):
            with self.subTest(photo=photo):
                self.execute(
                    "UPDATE objects_roof SET photo = ?, xp = 72 "
                    "WHERE name = ?",
                    photo, name,
                )
                await base_run()
                expected = BEGOVOY_PHOTO if photo.startswith("https:") else (
                    photo
                )
                self.assertEqual(
                    await game.get_object("roof", name),
                    {**original, "photo": expected, "xp": 72},
                )

    async def test_vokzal_photo_migration_preserves_custom_photo_and_points(self):
        name = "Vokzal 1853"
        await base_run()
        original = await game.get_object("roof", name)
        self.assertEqual(original["photo"], VOKZAL_1853_PHOTO)
        for photo, expected in (
            (base.LEGACY_VOKZAL_1853_PHOTO, VOKZAL_1853_PHOTO),
            ("", VOKZAL_1853_PHOTO),
            ("uploaded-file-id", "uploaded-file-id"),
        ):
            with self.subTest(photo=photo):
                self.execute(
                    "UPDATE objects_roof SET photo = ?, xp = 21 WHERE name = ?",
                    photo, name,
                )
                await base_run()
                self.assertEqual(
                    await game.get_object("roof", name),
                    {**original, "photo": expected, "xp": 21},
                )

    async def test_paid_cooldown_bonus_applies_and_expires(self):
        await base_run()
        await game.user_register(1, "Игрок")
        now = 100_000
        with patch.object(purchases, "time", return_value=now):
            order = await purchases.create_order(1, "backpack")
            self.assertTrue(await purchases.approve_checkout(
                order, 1, "XTR", 10, "checkout"
            ))
            await purchases.settle_order(order, 1, "XTR", 10, "charge")
        with patch.object(game, "time", return_value=now):
            await game.play_action(1, "roof")
            self.assertEqual(await game.play_action(1, "roof"), 1500)
        with patch.object(game, "time", return_value=now + 86400):
            await game.play_action(1, "roof")
            self.assertEqual(await game.play_action(1, "roof"), 1800)

    async def test_persistent_storage_and_restart(self):
        with patch.object(base, "PROJECT_DIR", Path("/app")):
            with patch.dict(os.environ, BOT_DB_PATH=""):
                self.assertEqual(base._database_path(),
                                 Path("/app/data/db.sqlite3"))
            nested = self.path.parent / "data" / "db.sqlite3"
            with patch.dict(os.environ, BOT_DB_PATH=str(nested)):
                await base_run()
                await game.user_register(1, "Игрок")
                award = await game.play_action(1, "roof")
                await base_run()
                self.assertTrue(nested.is_file())
                self.assertEqual((await game.get_user_data(1))["xp_total"],
                                 award["xp"])

    async def test_discoveries_and_group_scores_survive_level_up(self):
        await base_run()
        await game.user_register(1, "Игрок")
        self.execute("UPDATE objects_ride SET min_level=1 WHERE name != 'ЭП2Д'")
        first = await game.play_action(1, "ride", -10)
        self.execute("UPDATE users SET last_laz_time = 0")
        second = await game.play_action(1, "ride", -20)
        self.assertTrue(first["new"])
        self.assertFalse(second["new"])
        await game.add_promo("LOCAL", 25, 1)
        await game.use_promo("LOCAL", 1, -10)
        self.execute("UPDATE users SET xp_roof=100, xp_ride=100, "
                     "xp_stalk=100, xp_dig=100, object_status=1")
        self.assertEqual(await game.level_up(1), 1)
        await base_run()
        self.assertEqual((await game.collection_counts(1))["ride"], (1, 10))
        self.assertEqual((await game.get_chat_top(-10))[0]["xp"],
                         first["xp"] + 25)
        self.assertEqual((await game.get_chat_top(-20))[0]["xp"], second["xp"])
        self.assertEqual(await game.get_chat_top(-30), [])

    async def test_editor_commits_and_preserves_playable_ranges(self):
        await base_run()
        self.execute(
            "UPDATE objects_dig SET min_level=1 WHERE name != ?",
            "Заброшенное купольное убежище",
        )
        old = await game.get_object("dig", "Заброшенное купольное убежище")
        edited = dict(old, xp=50)
        await game.save_object("dig", edited, old)
        await base_run()
        self.assertEqual(await game.get_object("dig", old["name"]), edited)
        with self.assertRaises(ValueError):
            await game.save_object("dig", dict(old, xp=60), old)
        with self.assertRaises(ValueError):
            await game.save_object("dig", dict(edited, min_level=1), edited)
        self.assertEqual(await game.get_object("dig", old["name"]), edited)

    async def test_move_updates_collections_targets_and_open_parades(self):
        await base_run()
        await game.user_register(1, "Игрок")
        name = "ЖК Дом на Беговой"
        old = await game.get_object("roof", name)
        self.execute("INSERT INTO discoveries VALUES (1, 'roof', ?)", name)
        self.execute(
            "INSERT INTO parades (chat_id, command_id, category, object_name, "
            "members, base_risk, deadline) VALUES (-1, 1, 'roof', ?, '[1]', 33, 99)",
            name,
        )
        await game.save_object("stalk", old, old, source="roof")
        await base_run()
        self.assertIsNone(await game.get_object("roof", name))
        self.assertEqual(await game.get_object("stalk", name), old)
        self.assertEqual((await game.get_level_progress(1))["commands"], ["stalk"])
        renamed = dict(old, name="Башня", xp=77)
        await game.save_object("dig", renamed, old, source="stalk")
        await base_run()
        self.assertIsNone(await game.get_object("roof", name))
        self.assertIsNone(await game.get_object("stalk", name))
        self.assertEqual(await game.get_object("dig", "Башня"), renamed)
        self.assertEqual(self.execute("SELECT * FROM discoveries"), [(1, "dig", "Башня")])
        self.assertEqual(
            self.execute("SELECT category, object_name, base_risk FROM parades"),
            [("dig", "Башня", 33)],
        )
        progress = await game.get_level_progress(1)
        self.assertEqual(progress["commands"], ["dig"])
        self.assertEqual(progress["requirements"]["object"], "Башня")
        with self.assertRaises(ValueError):
            await game.save_object("ride", old, old, source="roof")

    async def test_move_rolls_back_on_collision_or_empty_level(self):
        await base_run()
        old = await game.get_object("ride", "Аврора")
        self.execute("INSERT INTO discoveries VALUES (2, 'ride', 'Аврора')")
        self.execute("UPDATE objects_ride SET min_level=1 WHERE name != 'Аврора'")
        other = await game.get_object("dig", "Убежище НИИ")
        with self.assertRaisesRegex(ValueError, "уже есть"):
            await game.save_object("dig", dict(old, name=other["name"]), old,
                                   source="ride")
        with self.assertRaisesRegex(ValueError, "уровне 0"):
            await game.save_object("dig", old, old, source="ride")
        self.assertEqual(await game.get_object("ride", "Аврора"), old)
        self.assertEqual(await game.get_object("dig", other["name"]), other)
        self.assertIsNone(await game.get_object("dig", "Аврора"))
        self.assertEqual(self.execute("SELECT * FROM moved_objects"), [])
        self.assertEqual(self.execute("SELECT * FROM discoveries"), [(2, "ride", "Аврора")])

    async def test_parallel_actions_share_one_cooldown(self):
        await base_run()
        await game.user_register(1, "Игрок")
        actions = ["roof", "dig", "stalk", "ride"]
        results = await asyncio.gather(
            *(game.play_action(1, action) for action in actions)
        )
        awards = [entry for entry in results if isinstance(entry, dict)]
        waits = [entry for entry in results if isinstance(entry, int)]
        self.assertEqual(len(awards), 1)
        self.assertEqual(len(waits), 3)
        self.assertTrue(all(wait > 0 for wait in waits))
        profile = await game.get_user_data(1)
        winning_action = actions[results.index(awards[0])]
        self.assertEqual(profile["xp_total"], awards[0]["xp"])
        self.assertEqual(profile[f"xp_{winning_action}"], awards[0]["xp"])
        self.assertGreater(profile["last_laz_time"], 0)

    async def test_parallel_redemptions_honor_limit_and_one_per_player(self):
        await base_run()
        for player in range(1, 4):
            await game.user_register(player, f"Игрок {player}")
        await game.add_promo("BONUS", xp=17, activations=2)
        await asyncio.gather(
            *(game.use_promo("bonus", player) for player in (1, 1, 2, 2, 3))
        )
        profiles = [await game.get_user_data(i) for i in range(1, 4)]
        self.assertEqual(sorted(p["xp_total"] for p in profiles), [0, 17, 17])
        for profile in profiles:
            actions = ("roof", "dig", "stalk", "ride")
            scores = [profile[f"xp_{action}"] for action in actions]
            self.assertEqual(sum(scores), profile["xp_total"])

    async def test_level_up_is_atomic_and_max_level_is_playable(self):
        await base_run()
        await game.user_register(1, "Игрок")
        self.execute(
            "UPDATE users SET xp_roof = 99999, xp_dig = 99999, "
            "xp_ride = 99999, xp_stalk = 99999, xp_total = 399996, "
            "object_status = 1 WHERE tg_id = 1"
        )
        results = await asyncio.gather(game.level_up(1), game.level_up(1))
        self.assertCountEqual(results, [1, None])
        profile = await game.get_user_data(1)
        for key in ("xp_total", "xp_roof", "xp_dig", "xp_ride", "xp_stalk"):
            self.assertEqual(profile[key], 0)
        self.assertFalse(profile["object_status"])
        self.execute("UPDATE users SET level = 10 WHERE tg_id = 1")
        self.assertIsNone(await game.level_up(1))
        self.assertIsInstance(await game.play_action(1, "roof"), dict)

    async def test_level_targets_and_all_actions_are_reachable(self):
        await base_run()
        levels = self.execute("SELECT level, object FROM levels")
        self.assertEqual(sorted(row[0] for row in levels), list(range(1, 11)))
        tables = (
            "objects_roof",
            "objects_ride",
            "objects_stalk",
            "objects_dig",
        )
        self.assertEqual(len({target for _, target in levels}), 10)
        for next_level, target in levels:
            available = set()
            for table in tables:
                objects = self.execute(
                    f"SELECT name FROM {table} "
                    "WHERE ? BETWEEN min_level AND last_level",
                    next_level - 1,
                )
                self.assertTrue(objects, (table, next_level))
                available.update(row[0] for row in objects)
            self.assertIn(target, available)

    async def test_repeated_level_targets_upgrade_without_losing_progress(self):
        await base_run()
        self.execute("UPDATE levels SET object = 'ЖК Дом на Беговой' WHERE level >= 3")
        self.execute("UPDATE levels SET xp = 320 WHERE level = 3")
        self.execute("UPDATE levels SET object = 'Казанский собор' WHERE level = 4")
        self.execute("UPDATE objects_roof SET min_level = 10 WHERE name = 'Главное здание МГУ'")
        await game.user_register(1, "Игрок")
        self.execute("UPDATE users SET level = 2, object_status = 1")
        await base_run()
        await base_run()
        progress = await game.get_level_progress(1)
        self.assertEqual(progress["requirements"], {"xp": 320, "object": "Заброшенная обсерватория"})
        self.assertEqual(progress["commands"], ["stalk"])
        self.assertTrue(progress["status"]["object"])
        self.assertEqual(self.execute("SELECT object FROM levels WHERE level IN (4, 8) ORDER BY level"),
                         [("Казанский собор",), ("ЖК Дом на Беговой",)])

    async def test_event_cannot_block_actions_or_level_target(self):
        await base_run()
        await game.user_register(1, "Игрок")
        for field, value in (("cd", -1), ("prim", 101), ("level", 11)):
            with self.assertRaises(ValueError):
                await game.set_event_parameters(field, value)
        await game.set_event_parameters("level", 10)
        await game.set_event_active(True)
        self.execute("UPDATE objects_roof SET last_level=0")
        target = (await game.get_level_progress(1))["requirements"]["object"]
        self.assertEqual((await game.play_action(1, "roof"))["name"], target)
        self.execute("UPDATE users SET level=10, last_laz_time=0")
        self.execute("UPDATE event SET level=2147483647")
        self.assertIsInstance(await game.play_action(1, "ride"), dict)

    async def test_activity_uses_its_own_minimum_level(self):
        await base_run()
        await game.user_register(1, "Игрок")
        self.execute("UPDATE objects_ride SET min_level = 1")
        self.assertIsNone(await game.play_action(1, "ride"))
        self.assertEqual((await game.get_user_data(1))["last_laz_time"], 0)
        self.assertIsInstance(await game.play_action(1, "roof"), dict)

    async def test_loading_legacy_database_preserves_progress(self):
        self.execute(
            "CREATE TABLE users (tg_id INTEGER PRIMARY KEY, name TEXT, "
            "last_laz_time INTEGER, level INTEGER, object_status BOOLEAN, "
            "xp_total INTEGER, xp_roof INTEGER, xp_ride INTEGER, "
            "xp_dig INTEGER, xp_stalk INTEGER, items JSON)"
        )
        self.execute(
            "INSERT INTO users VALUES (1, 'Игрок', 10, 2, 1, 20, 2, 3, 5, "
            "10, ?)",
            '{"рюкзак": 1}',
        )
        self.execute(
            "CREATE TABLE codes (promo TEXT PRIMARY KEY, activations INTEGER, "
            "xp INTEGER, users JSON)"
        )
        self.execute(
            "CREATE TABLE objects_ride (name TEXT PRIMARY KEY, prim INTEGER, "
            "xp INTEGER, last_level INTEGER, photo TEXT)"
        )
        self.execute(
            "INSERT INTO objects_ride VALUES ('Пригородный', 20, 33, 5, 'id')"
        )
        self.execute("INSERT INTO codes VALUES ('BONUS', 2, 100, '[1]')")
        await base_run()
        await base_run()
        await game.user_register(1, "Новое имя")
        await game.use_promo("BONUS", 1)
        profile = await game.get_user_data(1)
        self.assertEqual(profile["name"], "Новое имя")
        self.assertEqual(profile["xp_total"], 20)
        self.assertEqual(profile["items"], {"рюкзак": 1})
        self.assertEqual(profile["level"], 2)
        self.assertTrue(profile["object_status"])
        self.assertEqual(profile["last_laz_time"], 10)
        obj = self.execute(
            "SELECT xp, min_level FROM objects_ride WHERE name = ?",
            "Пригородный",
        )
        self.assertEqual(obj, [(33, 0)])
        ranking = await game.get_global_top()
        self.assertEqual(ranking["total"][0]["xp"], 20)
        self.assertEqual(ranking["ride"][0]["xp"], 3)
        lobby = await parades.create(-10, 1, 1)
        await parades.participate(lobby.id, -10, 2, "Второй", "join")
        running, _ = await parades.participate(lobby.id, -10, 1, "Игрок", "start")
        final = await self.finish_running(running)
        self.assertEqual((await game.get_user_data(1))["xp_total"], 20 + final.result_xp)
