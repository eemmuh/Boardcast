import io
import unittest
from contextlib import redirect_stdout

from boardcast.cli import (
    parse_args,
    parse_height_ft_in,
    print_result,
    rider_from_args,
    to_mondo,
)
from boardcast.conditions import Conditions
from boardcast.recommend import Rider, recommend


class CliParseTests(unittest.TestCase):
    def test_height_accepts_feet_and_inches(self):
        self.assertEqual(parse_height_ft_in("5 10"), 70)
        self.assertEqual(parse_height_ft_in("5'10\""), 70)

    def test_boot_size_converts_to_mondo(self):
        self.assertEqual(to_mondo(10, "us-mens"), 28)
        self.assertEqual(to_mondo(8, "us-womens"), 25)
        self.assertEqual(to_mondo(27.5, "mondo"), 27.5)

    def test_flags_build_a_rider_without_prompts(self):
        args = parse_args(
            [
                "--units",
                "imperial",
                "--height",
                "5 10",
                "--weight",
                "170",
                "--boot-system",
                "us-mens",
                "--boot",
                "10.5",
                "--skill",
                "intermediate",
                "--style",
                "all-mountain",
                "--place",
                "Breckenridge",
            ]
        )
        rider = rider_from_args(args, "imperial")
        self.assertAlmostEqual(rider.height_cm, 177.8)
        self.assertAlmostEqual(rider.weight_kg, 77.11, places=1)
        self.assertEqual(rider.boot_mondo, 28.5)
        self.assertEqual(rider.skill, "intermediate")
        self.assertEqual(rider.style, "all-mountain")

    def test_result_layout_groups_the_recommendation(self):
        rider = Rider(
            height_cm=177.8,
            weight_kg=77.1,
            boot_mondo=28.5,
            skill="intermediate",
            style="all-mountain",
        )
        conditions = Conditions(
            place_name="Breckenridge",
            region="CO, USA",
            date="2026-12-25",
            elevation_m=3500,
            temp_min_c=-10,
            temp_max_c=-2,
            snow_cm=2,
            recent_snow_cm=0,
            wind_kmh=20,
            sources=["Open-Meteo"],
        )
        result = recommend(rider, "groomers")
        output = io.StringIO()
        with redirect_stdout(output):
            print_result("imperial", rider, conditions, result)
        text = output.getvalue()
        self.assertIn("Breckenridge, CO, USA", text)
        self.assertIn("\nConditions\n", text)
        self.assertIn("\nRider\n", text)
        self.assertIn("\nRecommendation\n", text)
        self.assertIn("\nBoards\n", text)
        self.assertIn(result.picks[0].label, text)
        self.assertNotIn(result.summary, text)


if __name__ == "__main__":
    unittest.main()
