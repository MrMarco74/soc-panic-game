import re
from dataclasses import dataclass, field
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
class DamageReduction:
    amount: int = 0
    percent: int = 0
    ongoing: bool = False


@dataclass
class DamageImmunity:
    pass


@dataclass
class PreventCard:
    card_type: Optional[str] = None


@dataclass
class ExtraPlay:
    target: str = "APT"


@dataclass
class DiscardCard:
    target: str = "SOC"
    card_type: Optional[str] = None
    count: int = 1


@dataclass
class PeekDeck:
    deck: str = "EVENT"


@dataclass
class RemoveCard:
    card_type: Optional[str] = None
    count: int = 1


@dataclass
class DamageBonus:
    amount: int = 0
    trigger: str = ""


@dataclass
class StageAdvance:
    amount: int = 1


@dataclass
class Insurance:
    recovery_amount: int = 15


@dataclass
class PointSteal:
    amount: int = 0


@dataclass
class StealCard:
    pass


@dataclass
class WinGame:
    pass


@dataclass
class RawEffect:
    description: str


Effect = Union[
    PointChange, CostMultiplier, SkipTurn, DrawCard, NegateNext, RevealCard,
    DamageReduction, DamageImmunity, PreventCard, ExtraPlay, DiscardCard,
    PeekDeck, RemoveCard, DamageBonus, RawEffect, StageAdvance, Insurance,
    PointSteal, StealCard, WinGame,
]


def parse_structured_effects(effects_list: list[dict]) -> list[Effect]:
    """Convert a JSON effects array into typed Effect objects."""
    results = []
    for eff in effects_list:
        etype = eff.get("type", "")
        if etype == "point_change":
            results.append(PointChange(target=eff.get("target", "SOC"), amount=eff.get("amount", 0)))
        elif etype == "cost_multiplier":
            results.append(CostMultiplier(factor=eff.get("factor", 2.0)))
        elif etype == "skip_turn":
            results.append(SkipTurn(target=eff.get("target", "SOC")))
        elif etype == "draw_card":
            results.append(DrawCard(count=eff.get("count", 1), from_category=eff.get("from")))
        elif etype == "negate_next":
            results.append(NegateNext(card_type=eff.get("card_type")))
        elif etype == "reveal":
            results.append(RevealCard(target=eff.get("target", "APT")))
        elif etype == "damage_reduction":
            results.append(DamageReduction(
                amount=eff.get("amount", 0),
                percent=eff.get("percent", 0),
                ongoing=eff.get("ongoing", False),
            ))
        elif etype == "damage_immunity":
            results.append(DamageImmunity())
        elif etype == "prevent_card":
            results.append(PreventCard(card_type=eff.get("card_type")))
        elif etype == "extra_play":
            results.append(ExtraPlay(target=eff.get("target", "APT")))
        elif etype == "discard":
            results.append(DiscardCard(
                target=eff.get("target", "SOC"),
                card_type=eff.get("card_type"),
                count=eff.get("count", 1),
            ))
        elif etype == "peek":
            results.append(PeekDeck(deck=eff.get("deck", "EVENT")))
        elif etype == "remove_card":
            results.append(RemoveCard(card_type=eff.get("card_type"), count=eff.get("count", 1)))
        elif etype == "damage_bonus":
            results.append(DamageBonus(amount=eff.get("amount", 0), trigger=eff.get("trigger", "")))
        elif etype == "stage_advance":
            results.append(StageAdvance(amount=eff.get("amount", 1)))
        elif etype == "insurance":
            results.append(Insurance(recovery_amount=eff.get("amount", 15)))
        elif etype == "point_steal":
            results.append(PointSteal(amount=eff.get("amount", 0)))
        elif etype == "steal_card":
            results.append(StealCard())
        elif etype == "win_game":
            results.append(WinGame())
        else:
            results.append(RawEffect(description=str(eff)))
    return results


def parse_card_effects(text_lines: list[str], cost: Optional[int] = None, effects_json: Optional[list] = None) -> list[Effect]:
    """Parse card effects. Prefers structured effects JSON if available, falls back to German text parsing."""
    if effects_json:
        return parse_structured_effects(effects_json)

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

    # SOC erhält N Punkte
    for m in re.finditer(r"SOC\s+erh.lt\s+(\d+)\s+Punkte?", full_text_n):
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

    # Aktiver Spieler erhält/gewinnt N Punkte
    for m in re.finditer(r"[Aa]ktiver?\s+[Ss]pieler\s+(?:erh.lt|gewinnt|bekommt)\s+(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="ACTIVE", amount=int(m.group(1))))

    # Aktiver Spieler verliert N Punkte
    for m in re.finditer(r"[Aa]ktiver?\s+[Ss]pieler\s+verliert\s+(\d+)\s+Punkte?", full_text_n):
        effects.append(PointChange(target="ACTIVE", amount=-int(m.group(1))))

    # verdreifacht (must check before verdoppelt)
    if re.search(r"verdreifacht?", full_text_n, re.IGNORECASE):
        effects.append(CostMultiplier(factor=3.0))
    # verdoppelt / Kosten verdoppeln
    elif re.search(r"verdoppel[nt]", full_text_n, re.IGNORECASE):
        effects.append(CostMultiplier(factor=2.0))

    # Verhindert (prevent card type)
    verhindert_match = re.search(r"[Vv]erhindert\s+(?:eine?\s+)?(?:kommende?\s+)?(.+?)(?:\s+vollständig)?(?:\.|,|$)", full_text_n)
    if verhindert_match:
        target_text = verhindert_match.group(1).strip().lower()
        card_type = None
        if "insider" in target_text or "bug" in target_text:
            card_type = "INSIDER"
        elif "apt" in target_text and "tool" in target_text:
            card_type = "APT_TOOLS"
        elif "apt" in target_text and "ziel" in target_text:
            card_type = "APT_TARGETS"
        elif "event" in target_text or "glitch" in target_text:
            card_type = "EVENT"
        elif "social" in target_text:
            card_type = "INSIDER"
        effects.append(PreventCard(card_type=card_type))

    # Neutralisiert
    elif re.search(r"[Nn]eutralisier", full_text_n):
        target_text = full_text_n.lower()
        card_type = None
        if "apt-tools" in target_text or "apt tools" in target_text:
            card_type = "APT_TOOLS"
        elif "apt" in target_text:
            card_type = "APT_TOOLS"
        effects.append(NegateNext(card_type=card_type))

    # Reduziert Schaden um N
    damage_red_match = re.search(r"[Rr]eduziert\s+(?:den\s+)?Schaden.*?um\s+(\d+)", full_text_n)
    if damage_red_match:
        effects.append(DamageReduction(amount=int(damage_red_match.group(1))))

    # 50% weniger Schaden
    if re.search(r"50\s*%\s*weniger\s+Schaden", full_text_n):
        effects.append(DamageReduction(percent=50))

    # keinen Punktverlust
    if re.search(r"keinen\s+Punktverlust", full_text_n):
        effects.append(DamageImmunity())

    # Entfernt ... dauerhaft
    remove_match = re.search(r"[Ee]ntfernt\s+(\d+)\s+.*?dauerhaft", full_text_n)
    if remove_match:
        count = int(remove_match.group(1))
        card_type = "INSIDER"
        if "bug" in full_text_n.lower():
            card_type = "INSIDER"
        elif "social" in full_text_n.lower():
            card_type = "INSIDER"
        effects.append(RemoveCard(card_type=card_type, count=count))

    # ansehen (peek)
    if re.search(r"darf.*ansehen|kann.*ansehen", full_text_n):
        deck = "EVENT"
        if "ablagestapel" in full_text_n.lower():
            deck = "DISCARD"
        effects.append(PeekDeck(deck=deck))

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

    # Negiert (only if not already handled by Neutralisiert/Verhindert)
    if not any(isinstance(e, (NegateNext, PreventCard)) for e in effects):
        if re.search(r"[Nn]egiert", full_text_n):
            negate_type = None
            if "BUG" in full_text.upper() or "INSIDER" in full_text.upper():
                negate_type = "INSIDER"
            elif "Event" in full_text or "EVENT" in full_text:
                negate_type = "EVENT"
            effects.append(NegateNext(card_type=negate_type))

    # Deckt ... auf
    if re.search(r"[Dd]eckt.*auf|aufdecken", full_text_n):
        effects.append(RevealCard(target="APT"))

    # Toolkarte abwerfen
    if re.search(r"[Tt]oolkarte\s+abwerfen|muss.*abwerfen", full_text_n):
        effects.append(DiscardCard(target="SOC", card_type="TOOL", count=1))

    # zweite Karte spielen
    if re.search(r"zweite\s+Karte\s+spielen|sofort.*eine.*zweite", full_text_n):
        effects.append(ExtraPlay(target="APT"))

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
