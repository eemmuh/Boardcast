import unittest

from boardcast.conditions import classify_condition


class ConditionTests(unittest.TestCase):
    def test_fresh_cold_snow_is_powder(self):
        label = classify_condition(
            temp_max_c=-4,
            temp_min_c=-12,
            snow_cm=12,
            recent_snow_cm=4,
            wind_kmh=20,
        )
        self.assertEqual(label, "powder")

    def test_warm_day_is_spring(self):
        label = classify_condition(
            temp_max_c=6,
            temp_min_c=-1,
            snow_cm=0,
            recent_snow_cm=0,
            wind_kmh=15,
        )
        self.assertEqual(label, "spring")

    def test_cold_dry_wind_is_ice(self):
        label = classify_condition(
            temp_max_c=-3,
            temp_min_c=-10,
            snow_cm=0,
            recent_snow_cm=0,
            wind_kmh=48,
            depth_cm=40,
        )
        self.assertEqual(label, "ice")

    def test_cold_calm_dry_day_is_groomers(self):
        label = classify_condition(
            temp_max_c=-2,
            temp_min_c=-8,
            snow_cm=0,
            recent_snow_cm=1,
            wind_kmh=18,
            depth_cm=80,
        )
        self.assertEqual(label, "groomers")


if __name__ == "__main__":
    unittest.main()
