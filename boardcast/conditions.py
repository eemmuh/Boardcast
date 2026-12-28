"""Turn weather numbers into a riding condition."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Conditions:
    place_name: str
    region: str
    date: str
    elevation_m: float | None
    temp_min_c: float
    temp_max_c: float
    snow_cm: float
    recent_snow_cm: float
    wind_kmh: float
    depth_cm: float | None = None
    snow_temp_c: float | None = None
    sources: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return classify_condition(
            temp_max_c=self.temp_max_c,
            temp_min_c=self.temp_min_c,
            snow_cm=self.snow_cm,
            recent_snow_cm=self.recent_snow_cm,
            wind_kmh=self.wind_kmh,
            depth_cm=self.depth_cm,
            snow_temp_c=self.snow_temp_c,
        )


def classify_condition(
    temp_max_c: float,
    temp_min_c: float,
    snow_cm: float,
    recent_snow_cm: float,
    wind_kmh: float,
    depth_cm: float | None = None,
    snow_temp_c: float | None = None,
) -> str:
    fresh = max(snow_cm, recent_snow_cm)
    cold_snow = temp_max_c <= 2 and (snow_temp_c is None or snow_temp_c <= 1)

    if fresh >= 8 and cold_snow:
        return "powder"
    if temp_max_c >= 3:
        return "spring"
    if wind_kmh >= 55 and fresh < 15:
        return "windy"

    thin = depth_cm is not None and depth_cm < 30
    freeze_thaw = temp_min_c <= -2 and temp_max_c >= 0
    windblown = temp_max_c <= -1 and wind_kmh >= 45
    if fresh < 4 and (thin or freeze_thaw or windblown):
        return "ice"
    return "groomers"
