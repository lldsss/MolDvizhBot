"""Regression tests for game state and the upgrade from the original schema."""

import asyncio
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from database import base, purchases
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
        self.assertEqual((await game.collection_counts(1))["ride"], (1, 4))
        self.assertEqual((await game.get_chat_top(-10))[0]["xp"],
                         first["xp"] + 25)
        self.assertEqual((await game.get_chat_top(-20))[0]["xp"], second["xp"])
        self.assertEqual(await game.get_chat_top(-30), [])

    async def test_editor_commits_and_preserves_playable_ranges(self):
        await base_run()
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
