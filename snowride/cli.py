"""Interactive command-line prompts for a snowboard recommendation."""

from __future__ import annotations

from datetime import date, datetime

from snowride.apis import ApiError, collect_conditions, find_resorts
from snowride.recommend import SKILLS, STYLES, Rider, recommend

BOOT_SYSTEMS = ("us-mens", "us-womens", "mondo")


def main() -> None:
    try:
        run()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        raise SystemExit(130) from None
    except (ApiError, ValueError) as exc:
        print(f"Error: {exc}")
        raise SystemExit(1) from None


def run() -> None:
    print("Snowride")
    print("Answer the prompts to get a board recommendation.\n")

    units = ask_choice("Units", ("imperial", "metric"))
    rider = ask_rider(units)
    place = ask_text("Resort or location")
    ride_date = ask_date()

    resorts = find_resorts(place)
    if not resorts:
        raise ValueError(f"No ski resort found for '{place}'.")
    resort = choose_resort(resorts)

    print("\nCollecting weather and snow conditions...")
    conditions = collect_conditions(resort, ride_date)
    result = recommend(rider, conditions.label)
    print_result(units, rider, conditions, result)


def ask_rider(units: str) -> Rider:
    if units == "imperial":
        height_cm = ask_parsed("Height (ft in, e.g. 5 10)", parse_height_ft_in) * 2.54
        weight_kg = ask_parsed("Weight (lb)", lambda raw: parse_positive(raw, "weight")) * 0.45359237
        default_boot = "us-mens"
    else:
        height_cm = ask_parsed("Height (cm)", lambda raw: parse_positive(raw, "height"))
        weight_kg = ask_parsed("Weight (kg)", lambda raw: parse_positive(raw, "weight"))
        default_boot = "mondo"

    boot_system = ask_choice("Boot system", BOOT_SYSTEMS, default=default_boot)
    boot_size = ask_parsed("Boot size", lambda raw: parse_positive(raw, "boot size"))
    skill = ask_choice("Skill", SKILLS)
    style = ask_choice("Riding style", STYLES)
    return Rider(
        height_cm=height_cm,
        weight_kg=weight_kg,
        boot_mondo=to_mondo(boot_size, boot_system),
        skill=skill,
        style=style,
    )


def choose_resort(resorts: list[dict]) -> dict:
    if len(resorts) == 1:
        resort = resorts[0]
        print(f"Using resort: {format_resort(resort)}")
        return resort

    print("\nMatching resorts:")
    for index, resort in enumerate(resorts, start=1):
        print(f"  {index}. {format_resort(resort)}")

    while True:
        raw = ask_text("Choose a resort number", default="1")
        if raw.isdigit() and 1 <= int(raw) <= len(resorts):
            return resorts[int(raw) - 1]
        print(f"Enter a number from 1 to {len(resorts)}.")


def print_result(units: str, rider: Rider, conditions, result) -> None:
    print()
    location = conditions.place_name
    if conditions.region:
        location = f"{location}, {conditions.region}"
    print(f"{location} — {conditions.date}")
    print(f"Conditions: {conditions.label}")
    print(
        "Mid-mountain: "
        f"{format_temp(conditions.temp_min_c, units)} to {format_temp(conditions.temp_max_c, units)}, "
        f"{format_snow(conditions.snow_cm, units)} new snow, "
        f"wind {format_wind(conditions.wind_kmh, units)}"
    )
    if conditions.recent_snow_cm:
        print(f"Recent snow: {format_snow(conditions.recent_snow_cm, units)}")
    if conditions.depth_cm is not None:
        print(f"Reported depth: {format_snow(conditions.depth_cm, units)}")
    print(f"Sources: {', '.join(conditions.sources)}")
    for note in conditions.notes:
        print(f"Note: {note}")

    print()
    print(result.summary)
    print(f"Rider: {format_rider(rider, units)}")
    print()
    for index, pick in enumerate(result.picks, start=1):
        print(f"{index}. {pick.label}")
        print(
            f"   {pick.length_cm} cm, waist {pick.waist_mm} mm, "
            f"flex {pick.flex}/10, {pick.profile}, {pick.shape}"
        )
        print(f"   Why: {', '.join(pick.reasons[:3])}")
    print("\nSize charts come from manufacturer specs. Try the board if you can.")


def ask_text(prompt: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if value:
            return value
        if default is not None:
            return default
        print("Please enter a value.")


def ask_choice(prompt: str, choices: tuple[str, ...], default: str | None = None) -> str:
    label = "/".join(choices)
    while True:
        value = ask_text(f"{prompt} [{label}]", default=default).lower()
        if value in choices:
            return value
        print(f"Choose one of: {label}")


def ask_parsed(prompt: str, parser):
    while True:
        try:
            return parser(ask_text(prompt))
        except ValueError as exc:
            print(exc)


def ask_date() -> date:
    today = date.today().isoformat()
    while True:
        raw = ask_text("Date (YYYY-MM-DD)", default=today)
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            print("Use YYYY-MM-DD.")


def parse_height_ft_in(raw: str) -> float:
    cleaned = raw.replace("'", " ").replace('"', " ").replace("-", " ")
    parts = cleaned.split()
    if len(parts) == 1:
        inches = parse_positive(parts[0], "height")
        if inches < 36:
            raise ValueError("Enter height as feet and inches, e.g. 5 10.")
        return inches
    if len(parts) != 2:
        raise ValueError("Enter height as feet and inches, e.g. 5 10.")
    feet = parse_positive(parts[0], "height")
    inches = float(parts[1])
    if inches < 0 or inches >= 12:
        raise ValueError("Inches must be between 0 and 11.")
    return feet * 12 + inches


def parse_positive(raw: str, label: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Enter a number for {label}.") from exc
    if value <= 0:
        raise ValueError(f"{label.capitalize()} must be greater than zero.")
    return value


def to_mondo(size: float, system: str) -> float:
    if system == "mondo":
        return size
    if system == "us-mens":
        return size + 18
    if system == "us-womens":
        return size + 17
    raise ValueError(f"Unknown boot system: {system}")


def format_resort(resort: dict) -> str:
    bits = [resort.get("name") or "Unknown resort"]
    place = ", ".join(
        part for part in (resort.get("state_province"), resort.get("country")) if part
    )
    if place:
        bits.append(place)
    if resort.get("distance_km") is not None:
        bits.append(f"{resort['distance_km']} km away")
    return " — ".join(bits) if len(bits) > 1 else bits[0]


def format_rider(rider: Rider, units: str) -> str:
    if units == "imperial":
        total_inches = rider.height_cm / 2.54
        feet = int(total_inches // 12)
        inches = round(total_inches - feet * 12)
        height = f"{feet}'{inches}\""
        weight = f"{rider.weight_kg / 0.45359237:.0f} lb"
    else:
        height = f"{rider.height_cm:.0f} cm"
        weight = f"{rider.weight_kg:.0f} kg"
    return (
        f"{height}, {weight}, mondo {rider.boot_mondo:.1f}, "
        f"{rider.skill}, {rider.style}"
    )


def format_temp(celsius: float, units: str) -> str:
    if units == "imperial":
        return f"{celsius * 9 / 5 + 32:.0f} F"
    return f"{celsius:.1f} C"


def format_snow(cm: float, units: str) -> str:
    if units == "imperial":
        return f"{cm / 2.54:.1f} in"
    return f"{cm:.1f} cm"


def format_wind(kmh: float, units: str) -> str:
    if units == "imperial":
        return f"{kmh / 1.60934:.0f} mph"
    return f"{kmh:.0f} km/h"
