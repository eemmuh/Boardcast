"""Look up a resort and collect weather plus snow conditions."""

from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from boardcast.conditions import Conditions

USER_AGENT = "boardcast/0.1 (personal snowboard recommender)"
SKIFORECAST = "https://api.skiforecast.app/api/v1"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
POWDERCOW = "https://powdercow.com/api/v1"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
CACHE_DIR = Path.home() / ".cache" / "boardcast"
INDEX_TTL_SECONDS = 24 * 60 * 60


class ApiError(RuntimeError):
    pass


def get_json(url: str) -> dict | list:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise ApiError(f"Request failed ({exc.code}): {url}") from exc
    except urllib.error.URLError as exc:
        raise ApiError(f"Could not reach {url}: {exc.reason}") from exc


def find_resorts(query: str) -> list[dict]:
    encoded = urllib.parse.quote(query)
    data = get_json(f"{SKIFORECAST}/resorts?search={encoded}&page_size=8")
    resorts = data.get("resorts", []) if isinstance(data, dict) else []
    if resorts:
        return resorts

    location = geocode(query)
    if location is None:
        return []
    return nearest_resorts(location["latitude"], location["longitude"])


def geocode(query: str) -> dict | None:
    params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "limit": 1})
    data = get_json(f"{NOMINATIM}?{params}")
    if not data:
        return None
    hit = data[0]
    return {
        "name": hit.get("display_name", query),
        "latitude": float(hit["lat"]),
        "longitude": float(hit["lon"]),
    }


def nearest_resorts(latitude: float, longitude: float, limit: int = 5) -> list[dict]:
    data = resort_index()
    resorts = data.get("resorts", []) if isinstance(data, dict) else []
    ranked = []
    for resort in resorts:
        if resort.get("latitude") is None or resort.get("longitude") is None:
            continue
        name = (resort.get("name") or "").lower()
        if (resort.get("run_count") or 0) < 20:
            continue
        if "private" in name or "boundary" in name:
            continue
        distance = _distance_km(
            latitude, longitude, float(resort["latitude"]), float(resort["longitude"])
        )
        ranked.append((distance, resort))
    ranked.sort(key=lambda item: item[0])
    nearby = []
    for distance, resort in ranked:
        if distance > 250 or len(nearby) >= limit:
            break
        item = dict(resort)
        item["distance_km"] = round(distance, 1)
        nearby.append(item)
    return nearby


def resort_index() -> dict:
    cached = _read_cache("resort-index.json")
    if cached is not None:
        return cached
    data = get_json(f"{SKIFORECAST}/resorts/index")
    if not isinstance(data, dict):
        raise ApiError("SkiForecast resort index was not a JSON object.")
    _write_cache("resort-index.json", data)
    return data


def resort_details(resort: dict) -> dict:
    resort_id = resort.get("id")
    if resort_id is None:
        return resort
    details = get_json(f"{SKIFORECAST}/resorts/{resort_id}")
    if isinstance(details, dict):
        merged = dict(resort)
        merged.update(details)
        return merged
    return resort


def collect_conditions(resort: dict, ride_date: date) -> Conditions:
    resort = resort_details(resort)
    elevation = _mid_elevation(resort)
    timezone = resort.get("timezone") or "auto"
    notes: list[str] = []
    sources: list[str] = []

    weather = _open_meteo_day(
        float(resort["latitude"]),
        float(resort["longitude"]),
        elevation,
        ride_date,
        timezone,
    )
    sources.append("Open-Meteo")

    ski = _skiforecast_day(resort.get("id"), ride_date)
    if ski:
        weather.update({key: ski[key] for key in ski if ski[key] is not None})
        sources.append("SkiForecast")
    elif resort.get("id") is not None:
        notes.append("SkiForecast has no outlook for this date; using Open-Meteo.")

    powder = None
    if ride_date == date.today():
        powder = _powdercow_match(resort.get("name", ""))
        if powder:
            sources.append("PowderCow")
            notes.append(
                f"PowderCow depth {powder['depth']} cm, "
                f"{powder['fresh48']} cm in the last 48 hours."
            )
        else:
            notes.append("PowderCow report unavailable; using the weather forecast.")

    recent = weather.get("recent_snow_cm", 0.0)
    depth = None
    snow_temp = None
    if powder:
        recent = max(recent, float(powder.get("fresh48") or 0))
        depth = float(powder["depth"]) if powder.get("depth") is not None else None
        snow_temp = powder.get("snowTemp")
        if depth is not None and depth < 30:
            notes.append("Base is thin, so expect firm or scraped-off snow.")

    region_bits = [resort.get("state_province"), resort.get("country")]
    region = ", ".join(bit for bit in region_bits if bit)
    return Conditions(
        place_name=resort.get("name") or "Unknown resort",
        region=region,
        date=ride_date.isoformat(),
        elevation_m=elevation,
        temp_min_c=float(weather["temp_min_c"]),
        temp_max_c=float(weather["temp_max_c"]),
        snow_cm=float(weather.get("snow_cm") or 0),
        recent_snow_cm=float(recent or 0),
        wind_kmh=float(weather.get("wind_kmh") or 0),
        depth_cm=depth,
        snow_temp_c=float(snow_temp) if snow_temp is not None else None,
        sources=sources,
        notes=notes,
    )


def _open_meteo_day(
    latitude: float,
    longitude: float,
    elevation: float | None,
    ride_date: date,
    timezone: str,
) -> dict:
    today = date.today()
    daily = (
        "temperature_2m_max,temperature_2m_min,snowfall_sum,"
        "wind_speed_10m_max,weather_code"
    )
    params = {
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "daily": daily,
        "timezone": timezone,
        "start_date": (ride_date - timedelta(days=2)).isoformat(),
        "end_date": ride_date.isoformat(),
    }
    if elevation is not None:
        params["elevation"] = str(int(elevation))

    if ride_date < today - timedelta(days=92):
        url = f"{OPEN_METEO_ARCHIVE}?{urllib.parse.urlencode(params)}"
    else:
        if ride_date > today + timedelta(days=15):
            raise ApiError("Forecasts cover the next 15 days. Pick a nearer date, or a past date.")
        url = f"{OPEN_METEO}?{urllib.parse.urlencode(params)}"

    data = get_json(url)
    if not isinstance(data, dict) or "daily" not in data:
        raise ApiError("Open-Meteo did not return a daily forecast.")

    daily_data = data["daily"]
    try:
        index = daily_data["time"].index(ride_date.isoformat())
    except ValueError as exc:
        raise ApiError(f"No weather data for {ride_date.isoformat()}.") from exc

    recent = 0.0
    for day_index, day in enumerate(daily_data["time"]):
        if day < ride_date.isoformat():
            recent += float(daily_data["snowfall_sum"][day_index] or 0)

    return {
        "temp_min_c": float(daily_data["temperature_2m_min"][index]),
        "temp_max_c": float(daily_data["temperature_2m_max"][index]),
        "snow_cm": float(daily_data["snowfall_sum"][index] or 0),
        "recent_snow_cm": recent,
        "wind_kmh": float(daily_data["wind_speed_10m_max"][index] or 0),
    }


def _skiforecast_day(resort_id: int | None, ride_date: date) -> dict | None:
    if resort_id is None:
        return None
    try:
        data = get_json(f"{SKIFORECAST}/resorts/{resort_id}/forecast/extended?days=10")
    except ApiError:
        return None
    if not isinstance(data, dict):
        return None

    outlook = data.get("outlook") or {}
    days = list(outlook.get("early_days") or []) + list(outlook.get("days") or [])
    match = next((day for day in days if day.get("date") == ride_date.isoformat()), None)
    if not match:
        return None
    mid = (match.get("bands") or {}).get("mid") or {}
    return {
        "temp_min_c": mid.get("t_min_c"),
        "temp_max_c": mid.get("t_max_c"),
        "snow_cm": mid.get("snow_cm"),
        "wind_kmh": mid.get("wind_max_kmh"),
    }


def _powdercow_match(resort_name: str) -> dict | None:
    needle = _normalize(resort_name)
    if not needle:
        return None
    try:
        data = get_json(f"{POWDERCOW}/conditions")
    except ApiError:
        return None
    rows = data.get("rows", []) if isinstance(data, dict) else []
    for row in rows:
        names = {_normalize(row.get("name", "")), _normalize(row.get("slug", ""))}
        if any(needle in name or name in needle for name in names if name):
            return row
    return None


def _mid_elevation(resort: dict) -> float | None:
    base = resort.get("base_elevation")
    summit = resort.get("summit_elevation")
    if base is None or summit is None:
        return None
    return (float(base) + float(summit)) / 2


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def _normalize(value: str) -> str:
    return "".join(char for char in value.lower() if char.isalnum())


def _read_cache(name: str) -> dict | None:
    path = CACHE_DIR / name
    try:
        if not path.exists():
            return None
        if time.time() - path.stat().st_mtime > INDEX_TTL_SECONDS:
            return None
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _write_cache(name: str, data: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (CACHE_DIR / name).write_text(json.dumps(data))
    except OSError:
        return
