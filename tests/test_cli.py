import unittest

from snowride.cli import parse_height_ft_in, to_mondo


class CliParseTests(unittest.TestCase):
    def test_height_accepts_feet_and_inches(self):
        self.assertEqual(parse_height_ft_in("5 10"), 70)
        self.assertEqual(parse_height_ft_in("5'10\""), 70)

    def test_boot_size_converts_to_mondo(self):
        self.assertEqual(to_mondo(10, "us-mens"), 28)
        self.assertEqual(to_mondo(8, "us-womens"), 25)
        self.assertEqual(to_mondo(27.5, "mondo"), 27.5)


if __name__ == "__main__":
    unittest.main()
