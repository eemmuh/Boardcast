import unittest

from snowride.cli import parse_args, parse_height_ft_in, rider_from_args, to_mondo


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


if __name__ == "__main__":
    unittest.main()
