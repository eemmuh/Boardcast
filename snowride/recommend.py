"""Filter and score snowboards for a rider and riding condition."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files

SKILLS = ("beginner", "intermediate", "advanced", "expert")
STYLES = ("all-mountain", "park", "powder")
CONDITIONS = ("powder", "groomers", "ice", "spring", "windy")


@dataclass(frozen=True)
class Rider:
    height_cm: float
    weight_kg: float
    boot_mondo: float
    skill: str
    style: str


@dataclass(frozen=True)
class BoardPick:
    brand: str
    model: str
    length_cm: int
    wide: bool
    waist_mm: int
    flex: int
    profile: str
    shape: str
    score: float
    reasons: tuple[str, ...]

    @property
    def label(self) -> str:
        width = "W" if self.wide else ""
        return f"{self.brand} {self.model} {self.length_cm}{width}"


@dataclass(frozen=True)
class Recommendation:
    board_type: str
    length_min_cm: int
    length_max_cm: int
    summary: str
    picks: tuple[BoardPick, ...]


def load_boards() -> list[dict]:
    return json.loads(files("snowride").joinpath("boards.json").read_text())


def min_waist_mm(boot_mondo: float) -> float:
    """Approximate waist needed so toes and heels stay on the board."""
    return 244 + (boot_mondo - 26) * 4


def target_length_cm(rider: Rider) -> float:
    length = rider.height_cm * 0.88
    if rider.skill == "beginner":
        length -= 3
    elif rider.skill in {"advanced", "expert"}:
        length += 2
    if rider.style == "park":
        length -= 3
    elif rider.style == "powder":
        length += 3
    return length


def recommend(rider: Rider, condition: str, boards: list[dict] | None = None) -> Recommendation:
    if rider.skill not in SKILLS:
        raise ValueError(f"Unknown skill: {rider.skill}")
    if rider.style not in STYLES:
        raise ValueError(f"Unknown style: {rider.style}")
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown condition: {condition}")

    catalog = boards if boards is not None else load_boards()
    picks: list[BoardPick] = []
    for board in catalog:
        pick = _best_size(board, rider, condition)
        if pick is not None:
            picks.append(pick)

    picks.sort(key=lambda item: item.score, reverse=True)
    top = tuple(picks[:3])
    if not top:
        raise ValueError("No catalog board fits this rider, style, and boot size.")

    lengths = [pick.length_cm for pick in top]
    board_type = _board_type(rider, condition, top[0])
    summary = _summary(rider, condition, board_type, min(lengths), max(lengths))
    return Recommendation(
        board_type=board_type,
        length_min_cm=min(lengths),
        length_max_cm=max(lengths),
        summary=summary,
        picks=top,
    )


def _best_size(board: dict, rider: Rider, condition: str) -> BoardPick | None:
    if rider.skill not in board["skills"]:
        return None
    if rider.style not in board["styles"] and not _style_overlap(rider.style, board):
        return None

    needed_waist = min_waist_mm(rider.boot_mondo)
    target = target_length_cm(rider)
    if board.get("volume_shifted"):
        target -= 6

    best: BoardPick | None = None
    for size in board["sizes"]:
        if not _weight_fits(rider.weight_kg, size):
            continue
        if size["waist_mm"] + 2 < needed_waist:
            continue

        score, reasons = _score(board, size, rider, condition, target, needed_waist)
        pick = BoardPick(
            brand=board["brand"],
            model=board["model"],
            length_cm=size["length_cm"],
            wide=size["wide"],
            waist_mm=size["waist_mm"],
            flex=board["flex"],
            profile=board["profile"],
            shape=board["shape"],
            score=score,
            reasons=tuple(reasons),
        )
        if best is None or pick.score > best.score:
            best = pick
    return best


def _style_overlap(style: str, board: dict) -> bool:
    # All-mountain riders can use a versatile powder or park board.
    if style == "all-mountain":
        return True
    return False


def _weight_fits(weight_kg: float, size: dict) -> bool:
    return size["weight_min_kg"] - 3 <= weight_kg <= size["weight_max_kg"] + 3


def _score(
    board: dict,
    size: dict,
    rider: Rider,
    condition: str,
    target: float,
    needed_waist: float,
) -> tuple[float, list[str]]:
    score = 50.0
    reasons: list[str] = []

    mid = (size["weight_min_kg"] + size["weight_max_kg"]) / 2
    weight_gap = abs(rider.weight_kg - mid)
    score += max(0, 12 - weight_gap)
    reasons.append("weight sits in the board's range")

    length_gap = abs(size["length_cm"] - target)
    score += max(0, 10 - length_gap)
    if rider.style == "park" and size["length_cm"] <= target + 1:
        score += 3
        reasons.append("shorter length suits park riding")
    elif rider.style == "powder" and size["length_cm"] >= target - 1:
        score += 3
        reasons.append("longer length helps in powder")

    waist_extra = size["waist_mm"] - needed_waist
    if 0 <= waist_extra <= 8:
        score += 6
        reasons.append("waist width matches boot size")
    elif waist_extra > 12:
        score -= 3
        reasons.append("board is wider than needed, but still rideable")
    else:
        reasons.append("waist is close enough for this boot size")

    if rider.skill in board["skills"]:
        score += 8
        reasons.append(f"built for {rider.skill} riders")

    if rider.style in board["styles"]:
        score += 10
        reasons.append(f"matches {rider.style} riding")
    else:
        score -= 4

    flex = board["flex"]
    if rider.skill == "beginner":
        score += 6 if flex <= 4 else -6
        if flex <= 4:
            reasons.append("soft flex is easier to learn on")
    elif rider.skill == "intermediate":
        score += 4 if 4 <= flex <= 7 else -2
    else:
        score += 4 if flex >= 6 else -3

    score += _condition_score(board, rider, condition, reasons)
    return score, reasons


def _condition_score(board: dict, rider: Rider, condition: str, reasons: list[str]) -> float:
    profile = board["profile"]
    shape = board["shape"]
    flex = board["flex"]
    score = 0.0

    if condition == "powder":
        if shape == "directional" or profile in {"rocker", "hybrid"}:
            score += 8
            reasons.append("shape and profile help the board float")
        if rider.style != "park" and flex >= 5:
            score += 2
    elif condition == "ice":
        if profile == "camber":
            score += 8
            reasons.append("camber holds an edge on hard snow")
        if flex >= 6:
            score += 3
    elif condition == "spring":
        if profile in {"rocker", "hybrid", "flat"} or flex <= 6:
            score += 6
            reasons.append("softer or looser profile stays fun in soft snow")
    elif condition == "windy":
        if flex >= 6 and profile in {"camber", "hybrid"}:
            score += 6
            reasons.append("stable flex helps in windy, mixed snow")
    else:
        if profile in {"camber", "hybrid"}:
            score += 5
            reasons.append("profile works well on groomers")
        if "all-mountain" in board["styles"]:
            score += 2
    return score


def _board_type(rider: Rider, condition: str, pick: BoardPick) -> str:
    if rider.style == "park":
        base = "park twin"
    elif rider.style == "powder" or condition == "powder":
        base = "powder / directional"
    else:
        base = "all-mountain"

    if condition == "ice":
        return f"{base}, camber, medium-stiff"
    if condition == "spring":
        return f"{base}, forgiving flex"
    if condition == "windy":
        return f"{base}, stable flex"
    if pick.profile == "camber":
        return f"{base}, camber"
    if pick.profile in {"rocker", "hybrid", "flat"}:
        return f"{base}, {pick.profile}"
    return base


def _summary(
    rider: Rider,
    condition: str,
    board_type: str,
    length_min: int,
    length_max: int,
) -> str:
    if length_min == length_max:
        size = f"{length_min} cm"
    else:
        size = f"{length_min}–{length_max} cm"
    article = "an" if board_type[0] in "aeiou" else "a"
    return (
        f"{rider.skill} rider, {rider.style} setup. "
        f"For {condition} conditions, ride {article} {board_type} board around {size}."
    )
