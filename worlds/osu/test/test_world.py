from test.bases import WorldTestBase

from Options import OptionError


class OsuTestBase(WorldTestBase):
    game = "osu!"


class TestDefaultSettings(OsuTestBase):
    pass


class TestStandardOnlyStrict(OsuTestBase):
    options = {
        "difficulty_sync": "Strict_Any",
        "minimum_difficulty_standard": 300,
        "maximum_difficulty_standard": 500,
        "exclude_catch": True,
        "exclude_taiko": True,
        "exclude_4k": True,
        "exclude_7k": True,
        "exclude_other_keys": True,
    }

    def test_only_difficulties_in_range_are_picked(self) -> None:
        for beatmapset in self.world.pairs.values():
            chosen = [beatmap for beatmap in beatmapset["beatmaps"] if beatmap["id"] in beatmapset["diffs"]]
            self.assertTrue(chosen)
            for beatmap in chosen:
                self.assertEqual(beatmap["mode"], "osu")
                self.assertTrue(300 <= round(beatmap["sr"] * 100) <= 500)


class TestSettingProblems(OsuTestBase):
    auto_construct = False

    def test_star_rating_boundaries_are_included(self) -> None:
        self.world_setup()
        self.world.modes["osu"].minimum_difficulty = 230
        self.world.modes["osu"].maximum_difficulty = 230
        self.assertEqual(self.world.check_difficulties({"beatmaps": [{"mode": "osu", "sr": 2.3, "id": 1}]}), [1])

    def test_contradicting_settings_are_explained(self) -> None:
        self.options = {"minimum_length": 600, "maximum_length": 60}
        with self.assertRaisesRegex(OptionError, "minimum_length is higher than maximum_length"):
            self.world_setup()
