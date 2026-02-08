import random
import re
from typing import Optional


def roll_d6() -> int:
    return random.randint(1, 6)


def parse_dice_effect(effect_str: str) -> tuple[Optional[str], int]:
    """Parse German dice effect string into (target, points).

    Examples:
        'SOC -2 Punkte' -> ('SOC', -2)
        'Bonus +6 Punkte' -> ('ACTIVE', 6)
        'Nichts' -> (None, 0)
        'SOC −2 Punkte' -> ('SOC', -2)  (unicode minus)
    """
    if not effect_str or effect_str.strip().lower() == "nichts":
        return (None, 0)

    normalized = effect_str.replace("\u2212", "-").replace("\u2013", "-")

    match = re.search(r"([+-]?\d+)\s*Punkte?", normalized)
    if not match:
        return (None, 0)

    points = int(match.group(1))

    if "SOC" in effect_str.upper():
        return ("SOC", points)
    elif "APT" in effect_str.upper():
        return ("APT", points)
    elif "Bonus" in effect_str or "bonus" in effect_str:
        return ("ACTIVE", points)
    else:
        return ("ACTIVE", points)


def resolve_event_dice(card_dice_effect: dict, roll: int) -> dict:
    """Resolve a dice roll against a card's dice_effect.

    Args:
        card_dice_effect: dict with keys 'on_1', 'on_normal', 'on_6'
        roll: 1-6

    Returns:
        dict with 'roll', 'effect_text', 'target', 'points'
    """
    if roll == 1:
        effect_text = card_dice_effect.get("on_1", "Nichts")
    elif roll == 6:
        effect_text = card_dice_effect.get("on_6", "Nichts")
    else:
        effect_text = card_dice_effect.get("on_normal", "Nichts")

    target, points = parse_dice_effect(effect_text)

    return {
        "roll": roll,
        "effect_text": effect_text,
        "target": target,
        "points": points,
    }
