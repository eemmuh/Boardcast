"""Interactive command-line prompts for a snowboard recommendation."""

from __future__ import annotations

import argparse
from datetime import date, datetime

from boardcast.apis import ApiError, collect_conditions, find_resorts
from boardcast.conditions import Conditions
from boardcast.recommend import SKILLS, STYLES, Recommendation, Rider, recommend

BOOT_SYSTEMS = ("us-mens", "us-womens", "mondo")
UNITS = ("imperial", "metric")
LABEL_WIDTH = 10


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
        prog="boardcast",
        description="Recommend a snowboard from rider fit, resort, and weather.",
    )
    rider = parser.add_argument_group("rider")
    rider.add_argument("--units", choices=UNITS, help="imperial or metric")
    rider.add_argument("--height", help="imperial: 5 10, or metric centimeters")
    rider.add_argument("--weight", type=float, help="pounds or kilograms, matching --units")
    rider.add_argument("--boot-system", choices=BOOT_SYSTEMS, help="us-mens, us-womens, or mondo")
    rider.add_argument("--boot", type=float, help="boot size in the chosen boot system")
    rider.add_argument("--skill", choices=SKILLS, help="beginner, intermediate, advanced, or expert")
    rider.add_argument("--style", choices=STYLES, help="all-mountain, park, or powder")

    trip = parser.add_argument_group("trip")
    trip.add_argument("--place", help="resort name, town, or city")
    trip.add_argument("--date", help="ride date as YYYY-MM-DD; defaults to today with --place")
    trip.add_argument("--resort", type=int, help="match number when several resorts fit")
    return parser.parse_args(argv)


def run(args: argparse.Namespace | None = None) -> None:
    args = args or parse_args([])
    print("Boardcast")
    if _needs_prompts(args):
        print("Recommend a board from rider fit, resort, and weather.")

    if _needs_rider_prompts(args):
        print("\nRider")
    units = args.units or ask_choice("Units", UNITS)
    rider = rider_from_args(args, units)

    if _needs_trip_prompts(args):
        print("\nTrip")
    place = args.place or ask_text("Resort or location")
    ride_date = date_from_args(args)

    resorts = find_resorts(place)
    if not resorts:
        raise ValueError(f"No ski resort found for '{place}'.")
    resort = choose_resort(resorts, choice=args.resort, interactive=args.place is None)

    print(f"\nLooking up {format_resort(resort, distance=False)}...")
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
    style = args.style or ask_choice("Style", STYLES)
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
        return resorts[choice - 1]

    if len(resorts) == 1 or not interactive:
        return resorts[0]

    print("\nResorts")
    for index, resort in enumerate(resorts, start=1):
        print(f"  {index}. {format_resort(resort)}")

    while True:
        raw = ask_text("Choice", default="1")
        if raw.isdigit() and 1 <= int(raw) <= len(resorts):
            return resorts[int(raw) - 1]
        print(f"  Enter a number from 1 to {len(resorts)}.")


def print_result(
    units: str,
    rider: Rider,
    conditions: Conditions,
    result: Recommendation,
) -> None:
    print()
    print(format_place(conditions))
    print(conditions.date)

    print("\nConditions")
    print(f"  {conditions.label}")
    print_row(
        "Temp",
        f"{format_temp(conditions.temp_min_c, units)} to {format_temp(conditions.temp_max_c, units)}",
    )
    print_row("New snow", format_snow(conditions.snow_cm, units))
    if conditions.recent_snow_cm:
        print_row("Recent", format_snow(conditions.recent_snow_cm, units))
    if conditions.depth_cm is not None:
        print_row("Depth", format_snow(conditions.depth_cm, units))
    print_row("Wind", format_wind(conditions.wind_kmh, units))
    for note in conditions.notes:
        print(f"  {note}")

    print("\nRider")
    print(f"  {format_rider(rider, units)}")

    print("\nRecommendation")
    print(f"  {result.board_type}")
    print(f"  {format_size_range(result)}")

    print("\nBoards")
    for index, board in enumerate(result.picks, start=1):
        print(f"  {index}. {board.label}")
        print(
            f"     {board.waist_mm} mm waist, flex {board.flex}/10, "
            f"{board.profile}, {board.shape}"
        )
        print(f"     {', '.join(board.reasons[:3])}")

    print()
    print_row("Sources", ", ".join(conditions.sources))
    print("  Size charts follow manufacturer specs.")


def print_row(label: str, value: str) -> None:
    print(f"  {label:<{LABEL_WIDTH}} {value}")


def ask_text(prompt: str, default: str | None = None, show_default: bool = True) -> str:
    suffix = f" [{default}]" if default and show_default else ""
    while True:
        value = input(f"  {prompt}{suffix}: ").strip()
        if value:
            return value
        if default is not None:
            return default
        print("  Please enter a value.")


def ask_choice(prompt: str, choices: tuple[str, ...], default: str | None = None) -> str:
    hint = "/".join(choices)
    if default:
        hint = f"{hint}, default {default}"
    while True:
        value = ask_text(f"{prompt} [{hint}]", default=default, show_default=False).lower()
        if value in choices:
            return value
        print(f"  Choose one of: {'/'.join(choices)}")


def ask_parsed(prompt: str, parser):
    while True:
        try:
            return parser(ask_text(prompt))
        except ValueError as exc:
            print(f"  {exc}")


def ask_date() -> date:
    today = date.today().isoformat()
    while True:
        raw = ask_text("Date (YYYY-MM-DD)", default=today)
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            print("  Use YYYY-MM-DD.")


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


def format_resort(resort: dict, distance: bool = True) -> str:
    bits = [resort.get("name") or "Unknown resort"]
    place = ", ".join(
        part for part in (resort.get("state_province"), resort.get("country")) if part
    )
    if place:
        bits.append(place)
    label = ", ".join(bits)
    if distance and resort.get("distance_km") is not None:
        return f"{label}  {resort['distance_km']} km"
    return label


def format_place(conditions: Conditions) -> str:
    if conditions.region:
        return f"{conditions.place_name}, {conditions.region}"
    return conditions.place_name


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
        f"{height}, {weight}, boot {rider.boot_mondo:.1f} mondo, "
        f"{rider.skill}, {rider.style}"
    )


def format_size_range(result: Recommendation) -> str:
    if result.length_min_cm == result.length_max_cm:
        return f"{result.length_min_cm} cm"
    return f"{result.length_min_cm}–{result.length_max_cm} cm"


def format_temp(celsius: float, units: str) -> str:
    if units == "imperial":
        return f"{celsius * 9 / 5 + 32:.0f}°F"
    return f"{celsius:.1f}°C"


def format_snow(cm: float, units: str) -> str:
    if units == "imperial":
        return f"{cm / 2.54:.1f} in"
    return f"{cm:.1f} cm"


def format_wind(kmh: float, units: str) -> str:
    if units == "imperial":
        return f"{kmh / 1.60934:.0f} mph"
    return f"{kmh:.0f} km/h"


def _needs_prompts(args: argparse.Namespace) -> bool:
    return _needs_rider_prompts(args) or _needs_trip_prompts(args)


def _needs_rider_prompts(args: argparse.Namespace) -> bool:
    return any(
        value is None
        for value in (
            args.units,
            args.height,
            args.weight,
            args.boot_system,
            args.boot,
            args.skill,
            args.style,
        )
    )


def _needs_trip_prompts(args: argparse.Namespace) -> bool:
    return args.place is None
