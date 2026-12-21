"""Interactive command-line prompts for a snowboard recommendation."""

from __future__ import annotations

import argparse
from datetime import date, datetime

from snowride.apis import ApiError, collect_conditions, find_resorts
from snowride.recommend import SKILLS, STYLES, Rider, recommend

BOOT_SYSTEMS = ("us-mens", "us-womens", "mondo")
UNITS = ("imperial", "metric")


def main(argv: list[str] | None = None) -> None:
    try:
        run(parse_args(argv))
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        raise SystemExit(130) from None
    except (ApiError, ValueError) as exc:
        print(f"Error: {exc}")
        raise SystemExit(1) from None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recommend a snowboard from rider fit, resort, and weather."
    )
    parser.add_argument("--units", choices=UNITS)
    parser.add_argument("--height", help="Imperial: 5 10. Metric: centimeters.")
    parser.add_argument("--weight", type=float, help="Pounds or kilograms, matching --units.")
    parser.add_argument("--boot-system", choices=BOOT_SYSTEMS)
    parser.add_argument("--boot", type=float, help="Boot size in the chosen boot system.")
    parser.add_argument("--skill", choices=SKILLS)
    parser.add_argument("--style", choices=STYLES)
    parser.add_argument("--place", help="Resort name, town, or city.")
    parser.add_argument("--date", help="Ride date as YYYY-MM-DD. Defaults to today with flags.")
    parser.add_argument("--resort", type=int, help="1-based match number when several resorts fit.")
    return parser.parse_args(argv)


def run(args: argparse.Namespace | None = None) -> None:
    args = args or parse_args([])
    print("Snowride")
    if not _has_rider_flags(args):
        print("Answer the prompts to get a board recommendation.\n")

    units = args.units or ask_choice("Units", UNITS)
    rider = rider_from_args(args, units)
    place = args.place or ask_text("Resort or location")
    ride_date = date_from_args(args)

    resorts = find_resorts(place)
    if not resorts:
        raise ValueError(f"No ski resort found for '{place}'.")
    resort = choose_resort(resorts, choice=args.resort, interactive=args.place is None)

    print("\nCollecting weather and snow conditions...")
    conditions = collect_conditions(resort, ride_date)
    result = recommend(rider, conditions.label)
    print_result(units, rider, conditions, result)


def rider_from_args(args: argparse.Namespace, units: str) -> Rider:
    if units == "imperial":
        height_raw = args.height or ask_parsed("Height (ft in, e.g. 5 10)", lambda raw: raw)
        height_cm = parse_height_ft_in(str(height_raw)) * 2.54
        weight = args.weight if args.weight is not None else ask_parsed(
            "Weight (lb)", lambda raw: parse_positive(raw, "weight")
        )
        weight_kg = parse_positive(str(weight), "weight") * 0.45359237
        default_boot = "us-mens"
    else:
        height = args.height if args.height is not None else ask_parsed(
            "Height (cm)", lambda raw: parse_positive(raw, "height")
        )
        height_cm = parse_positive(str(height), "height")
        weight = args.weight if args.weight is not None else ask_parsed(
            "Weight (kg)", lambda raw: parse_positive(raw, "weight")
        )
        weight_kg = parse_positive(str(weight), "weight")
        default_boot = "mondo"

    boot_system = args.boot_system or ask_choice("Boot system", BOOT_SYSTEMS, default=default_boot)
    boot_size = args.boot if args.boot is not None else ask_parsed(
        "Boot size", lambda raw: parse_positive(raw, "boot size")
    )
    skill = args.skill or ask_choice("Skill", SKILLS)
    style = args.style or ask_choice("Riding style", STYLES)
    return Rider(
        height_cm=height_cm,
        weight_kg=weight_kg,
        boot_mondo=to_mondo(parse_positive(str(boot_size), "boot size"), boot_system),
        skill=skill,
        style=style,
    )


def date_from_args(args: argparse.Namespace) -> date:
    if args.date:
        try:
            return datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError("Use YYYY-MM-DD for --date.") from exc
    if args.place:
        return date.today()
    return ask_date()


def choose_resort(
    resorts: list[dict],
    choice: int | None = None,
    interactive: bool = True,
) -> dict:
    if choice is not None:
        if not 1 <= choice <= len(resorts):
            raise ValueError(f"--resort must be from 1 to {len(resorts)}.")
        resort = resorts[choice - 1]
        print(f"Using resort: {format_resort(resort)}")
        return resort

    if len(resorts) == 1 or not interactive:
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


def _has_rider_flags(args: argparse.Namespace) -> bool:
    return any(
        value is not None
        for value in (
            args.units,
            args.height,
            args.weight,
            args.boot,
            args.skill,
            args.style,
            args.place,
        )
    )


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
