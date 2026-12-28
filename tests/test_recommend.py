import unittest

from boardcast.recommend import Rider, load_boards, min_waist_mm, recommend, target_length_cm


class RecommendTests(unittest.TestCase):
    def test_beginner_gets_soft_board(self):
        rider = Rider(
            height_cm=170,
            weight_kg=68,
            boot_mondo=26.5,
            skill="beginner",
            style="all-mountain",
        )
        result = recommend(rider, "groomers")
        self.assertTrue(result.picks)
        self.assertLessEqual(result.picks[0].flex, 5)
        self.assertIn("beginner", result.summary)

    def test_park_style_prefers_park_boards(self):
        rider = Rider(
            height_cm=175,
            weight_kg=73,
            boot_mondo=27.5,
            skill="intermediate",
            style="park",
        )
        result = recommend(rider, "groomers")
        labels = " ".join(pick.label for pick in result.picks)
        self.assertTrue(
            any(name in labels for name in ("DOA", "Skate Banana", "Mountain Twin", "Instigator"))
        )

    def test_wide_boot_gets_wide_or_wide_enough_board(self):
        rider = Rider(
            height_cm=183,
            weight_kg=86,
            boot_mondo=30,
            skill="advanced",
            style="all-mountain",
        )
        result = recommend(rider, "ice")
        needed = min_waist_mm(rider.boot_mondo)
        for pick in result.picks:
            self.assertGreaterEqual(pick.waist_mm + 2, needed)

    def test_powder_condition_can_surface_directional_board(self):
        rider = Rider(
            height_cm=178,
            weight_kg=77,
            boot_mondo=28,
            skill="advanced",
            style="powder",
        )
        result = recommend(rider, "powder")
        self.assertTrue(any(pick.shape == "directional" for pick in result.picks))

    def test_beginner_summary_matches_soft_board(self):
        rider = Rider(173, 68, 27, "beginner", "park")
        result = recommend(rider, "ice")
        self.assertIn("soft flex", result.board_type)
        self.assertNotIn("medium-stiff", result.summary)

    def test_all_mountain_excludes_park_only_boards(self):
        rider = Rider(170, 68, 26.5, "beginner", "all-mountain")
        result = recommend(rider, "groomers")
        boards = {f"{board['brand']} {board['model']}": board for board in load_boards()}
        for pick in result.picks:
            styles = boards[f"{pick.brand} {pick.model}"]["styles"]
            self.assertIn("all-mountain", styles)

    def test_park_and_powder_require_matching_style(self):
        boards = {f"{board['brand']} {board['model']}": board for board in load_boards()}

        park = recommend(Rider(175, 73, 27.5, "intermediate", "park"), "groomers")
        for pick in park.picks:
            self.assertIn("park", boards[f"{pick.brand} {pick.model}"]["styles"])

        powder = recommend(Rider(178, 77, 28, "advanced", "powder"), "powder")
        for pick in powder.picks:
            self.assertIn("powder", boards[f"{pick.brand} {pick.model}"]["styles"])

    def test_target_length_shortens_for_beginners(self):
        beginner = Rider(178, 75, 28, "beginner", "all-mountain")
        expert = Rider(178, 75, 28, "expert", "all-mountain")
        self.assertLess(target_length_cm(beginner), target_length_cm(expert))


if __name__ == "__main__":
    unittest.main()
