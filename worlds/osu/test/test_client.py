import asyncio
import os
import tempfile
import unittest
from types import SimpleNamespace

from NetUtils import NetworkItem

from .. import Client


def make_set(set_id: int, *beatmaps: tuple, diffs: list = None) -> dict:
    return {"id": set_id, "artist": "Artist", "title": f"Title {set_id}",
            "beatmaps": [{"id": i, "mode": mode, "sr": sr} for i, mode, sr in beatmaps],
            "diffs": diffs if diffs is not None else [beatmaps[0][0]]}


class FakeContext(SimpleNamespace):
    def __init__(self):
        pairs = {"Song 1": make_set(10, (101, "osu", 2.0), (102, "osu", 4.5)),
                 "Song 2": make_set(20, (201, "4k", 3.0)),
                 "Victory": make_set(30, (301, "taiko", 3.0))}
        super().__init__(pairs=pairs, items_received=[], missing_locations=set(), locations_checked=set(),
                         finished_game=False, preformance_points_needed=1, difficulty_sync=0, minimum_grade=0,
                         disallow_converts=False, disable_difficulty_reduction=False, sent=[])
        base = Client.osu_base_id
        self.items_received = [NetworkItem(base, 0, 0), NetworkItem(base + 1, 0, 0)]
        self.missing_locations = {base, base + 1, base + 2, base + 3}

    async def send_msgs(self, msgs):
        self.sent.extend(msgs)


def make_score(set_id=10, beatmap_id=101, passed=True, mods=(), ruleset=0):
    return {"passed": passed, "beatmap_id": beatmap_id, "ruleset_id": ruleset, "rank": "A", "accuracy": 0.95,
            "legacy_score_id": None, "mods": [{"acronym": mod} for mod in mods],
            "beatmapset": {"id": set_id, "title": f"Title {set_id}"}, "beatmap": {"version": "Hard"}}


class TestSongList(unittest.TestCase):
    def test_mania_filter(self) -> None:
        ctx = FakeContext()
        for mode in ("mania", "4k", "o!m"):
            self.assertEqual(Client.get_available_ids(ctx, mode), [1], mode)
        self.assertEqual(Client.get_available_ids(ctx, "7k"), [])
        self.assertEqual(Client.get_available_ids(ctx, "std"), [0])

    def test_goal_comes_first_once_unlocked(self) -> None:
        ctx = FakeContext()
        ctx.items_received.append(NetworkItem(Client.PERFORMANCE_POINTS_ID, 0, 0))
        self.assertEqual(Client.get_available_ids(ctx), [-1, 0, 1])

    def test_star_ratings_follow_difficulty_sync(self) -> None:
        ctx = FakeContext()
        self.assertEqual(Client.format_difficulties(ctx, ctx.pairs["Song 1"]), "osu 2.00-4.50*")
        ctx.difficulty_sync = 1
        self.assertEqual(Client.format_difficulties(ctx, ctx.pairs["Song 1"]), "osu 2.00*")


class TestChecks(unittest.IsolatedAsyncioTestCase):
    async def check(self, ctx, score) -> bool:
        self.output = []
        sent = Client.check_location(ctx, score, self.output.append)
        await asyncio.sleep(0)
        return sent

    async def test_clear_sends_both_locations_once(self) -> None:
        ctx = FakeContext()
        self.assertTrue(await self.check(ctx, make_score()))
        self.assertEqual(ctx.sent[0]["locations"], [Client.osu_base_id, Client.osu_base_id + 1])
        self.assertFalse(await self.check(ctx, make_score()))
        self.assertEqual(len(ctx.sent), 1)
        self.assertEqual(Client.get_available_ids(ctx), [1])

    async def test_refused_plays(self) -> None:
        cases = [({"passed": False}, {}), ({"set_id": 999}, {}),
                 ({"mods": ("DA",)}, {"disable_difficulty_reduction": True}),
                 ({"beatmap_id": 102}, {"difficulty_sync": 1}),
                 ({}, {"minimum_grade": 2}),
                 ({"ruleset": 3}, {"disallow_converts": True})]
        for score, settings in cases:
            ctx = FakeContext()
            vars(ctx).update(settings)
            self.assertFalse(await self.check(ctx, make_score(**score)), (score, settings))
            self.assertFalse(ctx.sent or ctx.locations_checked)

    async def test_locked_song(self) -> None:
        ctx = FakeContext()
        ctx.items_received = []
        self.assertFalse(await self.check(ctx, make_score()))
        self.assertIn("unlocked", self.output[0])

    async def test_goal_needs_points_and_is_remembered(self) -> None:
        ctx = FakeContext()
        score = make_score(set_id=30, beatmap_id=301)
        self.assertFalse(await self.check(ctx, score))
        ctx.items_received.append(NetworkItem(Client.PERFORMANCE_POINTS_ID, 0, 0))
        self.assertTrue(await self.check(ctx, score))
        self.assertTrue(ctx.finished_game)
        self.assertEqual(ctx.sent[0]["cmd"], "StatusUpdate")


class TestGrades(unittest.TestCase):
    def test_mania_grade_ignores_other_statistics(self) -> None:
        score = {"accuracy": 0.99, "ruleset_id": 3, "legacy_score_id": 1, "mods": [],
                 "statistics": {"perfect": 96, "great": 0, "miss": 0, "ignore_hit": 50}}
        self.assertEqual(Client.calculate_grade(score), "S")


class TestCommands(unittest.TestCase):
    def setUp(self) -> None:
        self.processor = Client.APosuClientCommandProcessor(SimpleNamespace(player_id="", pairs={}, token=""))
        self.output = []
        self.processor.output = self.output.append

    def test_player_id_accepts_profile_url(self) -> None:
        for text in ("123", "https://osu.ppy.sh/users/123", "https://osu.ppy.sh/users/123/fruits"):
            self.processor.ctx.player_id = ""
            self.processor._cmd_set_player_id(text)
            self.assertEqual(self.processor.ctx.player_id, "123", text)
        self.processor._cmd_set_player_id("my name")
        self.assertEqual(self.processor.ctx.player_id, "123")

    def test_song_numbers(self) -> None:
        self.assertIsNone(self.processor._resolve_song("1"))
        self.processor.ctx.pairs = FakeContext().pairs
        self.assertEqual(self.processor._resolve_song("2"), 1)
        self.assertEqual(self.processor._resolve_song("victory"), -1)
        for wrong in ("3", "-1", "abc", ""):
            self.assertIsNone(self.processor._resolve_song(wrong), wrong)


class TestSongRows(unittest.TestCase):
    def test_views_and_goal(self) -> None:
        ctx = FakeContext()
        ctx.missing_locations -= {Client.osu_base_id, Client.osu_base_id + 1}
        summary = lambda view, mode="": [(row["song"], row["status"]) for row in Client.song_rows(ctx, view, mode)]
        self.assertEqual(summary("all"), [("Goal", "locked"), ("Song 1", "done"), ("Song 2", "play")])
        self.assertEqual(summary("done"), [("Song 1", "done")])
        self.assertEqual(summary("play", "osu"), [])
        ctx.items_received.append(NetworkItem(Client.PERFORMANCE_POINTS_ID, 0, 0))
        self.assertEqual(summary("play"), [("Goal", "play"), ("Song 2", "play")])
        ctx.finished_game = True
        self.assertEqual(summary("play"), [("Song 2", "play")])


class TestNewSongs(unittest.TestCase):
    def make_context(self, path: str) -> FakeContext:
        ctx = FakeContext()
        ctx.slot, ctx.player_names = 1, {2: "Paul"}
        ctx.server, ctx.session_key = True, ("seed", "Me")
        ctx.known_items_path, ctx.known_key, ctx.known_count = path, "", 0
        ctx.new_baseline, ctx.opened_songs = None, set()
        ctx.items_received = [NetworkItem(Client.osu_base_id, -2, 0)]
        return ctx

    def test_songs_unlocked_later_are_new_until_opened(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "known.json")
            ctx = self.make_context(path)
            Client.update_known_items(ctx)
            self.assertFalse(any(row["new"] for row in Client.song_rows(ctx, "all")))

            ctx.items_received.append(NetworkItem(Client.osu_base_id + 1, 7, 2))
            Client.update_known_items(ctx)
            rows = {row["id"]: row for row in Client.song_rows(ctx, "all")}
            self.assertEqual((rows[20]["new"], rows[20]["origin"]), (True, ("player", "Paul")))
            self.assertEqual((rows[10]["new"], rows[10]["origin"]), (False, ("start", "")))
            ctx.opened_songs.add(20)
            self.assertFalse(any(row["new"] for row in Client.song_rows(ctx, "all")))

    def test_songs_unlocked_while_closed_are_new(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "known.json")
            Client.update_known_items(self.make_context(path))
            ctx = self.make_context(path)
            ctx.items_received.append(NetworkItem(Client.osu_base_id + 1, 7, 2))
            Client.update_known_items(ctx)
            self.assertEqual([row["id"] for row in Client.song_rows(ctx, "all") if row["new"]], [20])

    def test_tracked_modes_follow_the_run(self) -> None:
        ctx = FakeContext()
        ctx.auto_modes = []
        self.assertEqual(Client.tracked_modes(ctx), [])
        ctx.auto_modes = [Client.RUN_MODES]
        self.assertEqual(Client.tracked_modes(ctx), ["osu", "taiko", "mania"])


class TestJoining(unittest.IsolatedAsyncioTestCase):
    async def test_form_never_waits_for_the_command_box(self) -> None:
        for sent_password, expected in ((False, "This room needs a password."), (True, "Wrong room password.")):
            reasons = []
            ctx = SimpleNamespace(has_form=True, password=None, sent_password=sent_password, refuse=reasons.append)
            await Client.APosuContext.server_auth(ctx, True)
            self.assertEqual(reasons, [Client.tr(expected)])
