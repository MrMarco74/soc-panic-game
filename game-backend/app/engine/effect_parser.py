import re
from dataclasses import dataclass
from typing import Optional, Union


@dataclass
class PointChange:
    target: str  # "SOC", "APT", "ACTIVE", "OPPONENT"
    amount: int


@dataclass
class CostMultiplier:
    factor: float


@dataclass
class SkipTurn:
    target: str = "SOC"


@dataclass
class DrawCard:
    count: int = 1
    from_category: Optional[str] = None


@dataclass
class NegateNext:
    card_type: Optional[str] = None


@dataclass
class RevealCard:
    target: str = "APT"


@dataclass
class RawEffect:
    description: str


Effect = Union[PointChange, CostMultiplier, SkipTurn, DrawCard, NegateNext, RevealCard, RawEffect]


def parse_card_effects(text_lines: list[str], cost: Optional[int] = None) -> list[Effect]:
    """Parse German card text into structured effects."""
    effects = []
    full_text = " ".join(text_lines)

    # Normalize unicode
    full_text_n = full_text.replace("\u2212", "-").replace("\u2013", "-")

    # SOC verliert N Punkte
    for m in re.finditer(r"SOC(?:-Team)?\s+verliert\s+(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="SOC", amount=-int(m.group(1))))

    # SOC-Team gewinnt N Punkte
    for m in re.finditer(r"SOC(?:-Team)?\s+gewinnt\s+(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="SOC", amount=int(m.group(1))))

    # APT erhält +N Punkte
    for m in re.finditer(r"APT\s+(?:erh.lt|gewinnt|bekommt)\s+\+?(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="APT", amount=int(m.group(1))))

    # APT verliert N Punkte
    for m in re.finditer(r"APT(?:-Team)?\s+verliert\s+(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="APT", amount=-int(m.group(1))))

    # Reduziert APT-Punkte um N
    for m in re.finditer(r"[Rr]eduziert\s+APT-Punkte\s+um\s+(\d+)", full_text_n):
        effects.append(PointChange(target="APT", amount=-int(m.group(1))))

    # verdoppelt / Kosten verdoppeln
    if re.search(r"verdoppel[nt]", full_text_n, re.IGNORECASE):
        effects.append(CostMultiplier(factor=2.0))

    # Runde aussetzen
    if re.search(r"[Rr]unde\s+aussetzen", full_text_n):
        effects.append(SkipTurn(target="SOC"))

    # Ziehe eine zusätzliche Karte
    draw_match = re.search(r"[Zz]iehe?\s+(?:eine?\s+)?(?:zusätzliche?\s+)?(\d*)?\s*Karte(?:\s+aus\s+dem\s+(.*?)(?:-Stapel|\s|$))?", full_text_n)
    if draw_match:
        count = int(draw_match.group(1)) if draw_match.group(1) else 1
        source_raw = draw_match.group(2)
        from_category = None
        if source_raw:
            if "Bug" in source_raw or "Insider" in source_raw:
                from_category = "INSIDER"
            elif "Event" in source_raw or "Glitch" in source_raw:
                from_category = "EVENT"
            elif "Tool" in source_raw:
                from_category = "TOOL"
        effects.append(DrawCard(count=count, from_category=from_category))

    # Negiert
    if re.search(r"[Nn]egiert", full_text_n):
        negate_type = None
        if "BUG" in full_text.upper():
            negate_type = "BUG"
        elif "INSIDER" in full_text.upper():
            negate_type = "INSIDER"
        elif "Event" in full_text or "EVENT" in full_text:
            negate_type = "EVENT"
        effects.append(NegateNext(card_type=negate_type))

    # Deckt ... auf
    if re.search(r"[Dd]eckt.*auf|aufdecken", full_text_n):
        effects.append(RevealCard(target="APT"))

    # Fallback: use cost for point change
    if not effects and cost is not None and cost != 0:
        if cost < 0:
            effects.append(PointChange(target="SOC", amount=abs(cost)))
        else:
            effects.append(PointChange(target="SOC", amount=-cost))

    return effects


def parse_point_value_from_text(text_lines: list[str]) -> Optional[int]:
    """Extract numeric point value from card text."""
    full_text = " ".join(text_lines).replace("\u2212", "-").replace("\u2013", "-")

    # Look for patterns like "verliert N Punkte" or "gewinnt N Punkte"
    m = re.search(r"(\d+)\s+Punkte", full_text)
    if m:
        return int(m.group(1))
    return None
