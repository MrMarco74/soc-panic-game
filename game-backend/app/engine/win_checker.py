import re
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Card, GameState, PlayerGameState


def parse_stages_from_card(card_text: list[str]) -> list[dict]:
    """Parse stage information from APT target card text.

    Returns list of dicts: [{index, name, optional}, ...]
    """
    stages = []
    for line in card_text:
        match = re.match(r"Stage\s+(\d+):\s*(.+)", line, re.IGNORECASE)
        if match:
            stage_idx = int(match.group(1))
            stage_name = match.group(2).strip()
            optional = "(Optional)" in stage_name or "(optional)" in stage_name
            clean_name = re.sub(r"\s*\(Optional\)\s*", "", stage_name, flags=re.IGNORECASE).strip()
            stages.append({
                "index": stage_idx,
                "name": clean_name,
                "optional": optional,
            })
    stages.sort(key=lambda s: s["index"])
    return stages


def get_final_required_stage(stages: list[dict]) -> int:
    """Get the highest non-optional stage index (the final required stage for APT to win)."""
    required = [s for s in stages if not s["optional"]]
    if not required:
        return max((s["index"] for s in stages), default=0)
    return max(s["index"] for s in required)


def parse_points_per_stage(footer: str) -> int:
    """Parse points per stage from target card footer.

    E.g., '+5 Punkte * Stage' -> 5, '+6 Punkte * Stage' -> 6
    """
    if not footer:
        return 5
    match = re.search(r"\+?(\d+)\s*Punkte?\s*\*?\s*Stage", footer)
    if match:
        return int(match.group(1))
    return 5


def check_win(
    game_state: GameState,
    player_states: list[PlayerGameState],
    target_card: Optional[Card] = None,
    active_player_role: Optional[str] = None,
    decks: Optional[dict[str, int]] = None,
) -> Optional[tuple[str, str]]:
    """Check victory conditions.

    Args:
        decks: dict mapping deck category to remaining card count (e.g. {"DEFENSE": 3, "APT_TOOLS": 0}).

    Returns (winner, reason) or None if game continues.
    """
    soc_players = [ps for ps in player_states if not ps.switched_to_apt and _get_base_role(_get_player_role(ps)) != "APT"]
    apt_players = [ps for ps in player_states if ps.switched_to_apt or _get_base_role(_get_player_role(ps)) == "APT"]

    # APT completes final required stage
    if target_card and game_state.apt_target_card_id:
        stages = parse_stages_from_card(target_card.text or [])
        final_stage = get_final_required_stage(stages)
        if game_state.apt_target_stage >= final_stage and final_stage > 0:
            return ("APT", "target_completed")

    # Check points — both SOC and APT can lose by hitting 0
    all_soc_zero = all(ps.points <= 0 for ps in soc_players) if soc_players else False
    all_apt_zero = all(ps.points <= 0 for ps in apt_players) if apt_players else False

    if all_soc_zero and all_apt_zero:
        if active_player_role == "APT":
            return ("SOC", "apt_points_zero") 
        else:
            return ("APT", "soc_points_zero")

    if all_soc_zero and soc_players:
        return ("APT", "soc_points_zero")
    
    if all_apt_zero and apt_players:
        return ("SOC", "apt_points_zero")

    # Check decks empty
    if decks is not None:
        soc_deck_categories = ("DEFENSE", "TOOL")
        apt_deck_categories = ("APT_TOOLS", "INSIDER")

        soc_decks_empty = all(decks.get(c, 0) == 0 for c in soc_deck_categories)
        apt_decks_empty = all(decks.get(c, 0) == 0 for c in apt_deck_categories)

        if apt_decks_empty and apt_players:
            return ("SOC", "apt_decks_empty")
        if soc_decks_empty and soc_players:
            return ("APT", "soc_decks_empty")

    # APT stalled for 3 consecutive rounds (SOC defense held)
    stats = game_state.stats or {}
    apt_stalled = stats.get("apt_stalled_rounds", 0)
    if apt_stalled >= 3 and soc_players:
        return ("SOC", "apt_stalled")

    # Round 8 cleanup done
    if (
        game_state.round_number >= game_state.max_rounds
        and game_state.phase == "CLEANUP"
    ):
        return ("SOC", "survived_all_rounds")

    return None


def _get_player_role(ps: PlayerGameState) -> str:
    """Get player role from the associated player object."""
    if ps.player:
        return ps.player.role
    return ""


def _get_base_role(role: str) -> str:
    """Normalize LLM roles to their base roles."""
    if role == "APT_LLM": return "APT"
    if role == "SOC_LLM": return "SOC"
    return role
