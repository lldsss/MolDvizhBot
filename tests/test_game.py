"""Regression tests for game state and the upgrade from the original schema."""

import asyncio
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from database import requests as game
from database.base import base_run


class GameTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "game.sqlite3"
        self.enterContext(patch.dict(os.environ, BOT_DB_PATH=str(self.path)))

    def execute(self, query, *parameters):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            return conn.execute(query, parameters).fetchall()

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
