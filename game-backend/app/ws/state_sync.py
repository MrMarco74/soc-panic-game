from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.engine.win_checker import parse_stages_from_card
from app.models.db_models import (
    Card,
    CyremScenario,
    Deck,
    GameLog,
    GameState,
    Player,
    PlayerGameState,
    Room,
)


async def create_player_view(
    db: AsyncSession, room: Room, player: Player, follow_side: Optional[str] = None
) -> dict:
    """Create a filtered game state view for a specific player (fog of war)."""
    gs = room.game_state
    if not gs and room.status != "LOBBY":
        await db.refresh(room, ["game_state"])
        gs = room.game_state
    if not gs:
        return _lobby_view(room, player)

    # Load all player states
    result = await db.execute(
        select(PlayerGameState)
        .where(PlayerGameState.game_state_id == gs.id)
        .options(selectinload(PlayerGameState.player))
    )
    all_pgs = list(result.scalars().all())

    my_pgs = next((p for p in all_pgs if p.player_id == player.id), None)

    # Load decks for remaining card counts
    deck_result = await db.execute(select(Deck).where(Deck.game_state_id == gs.id))
    decks = {d.category: len(d.card_ids) for d in deck_result.scalars().all()}

    # Load target card if set
    target_card = None
    if gs.apt_target_card_id:
        target_card = await db.get(Card, gs.apt_target_card_id)

    # Determine effective role for fog-of-war filtering
    role = player.role
    is_spectator = role == "SPECTATOR"

    if is_spectator and follow_side:
        if follow_side == "GLOBAL":
            effective_role = "GM"
        elif follow_side in ("SOC", "APT"):
            effective_role = follow_side
        else:
            effective_role = "GM"
    else:
        effective_role = role

    # Normalize LLM bot roles to their base role for fog-of-war filtering
    def _base_role(r: str) -> str:
        if r == "APT_LLM":
            return "APT"
        if r == "SOC_LLM":
            return "SOC"
        return r

    effective_role = _base_role(effective_role)

    # Load game log filtered by effective role
    log_entries = await filter_game_log(db, gs.id, effective_role)

    # Load active scenario
    active_scenario = None
    if room.active_scenario_id:
        active_scenario = await db.get(CyremScenario, room.active_scenario_id)

    my_player_dict = None
    if is_spectator and effective_role in ("SOC", "APT"):
        # Spectator following SOC/APT: show that team's player state so the view
        # actually reflects real points/hand data instead of the spectator's own
        # empty game state (which always exists but has 0 points / empty hand).
        target_pgs = next((p for p in all_pgs if _base_role(p.player.role) == effective_role), None)
        if target_pgs:
            my_player_dict = _build_my_player(target_pgs, player, is_host=False)
    elif my_pgs:
        my_player_dict = _build_my_player(my_pgs, player, is_host=(player.id == room.host_player_id))

    view = {
        "room_code": room.room_code,
        "status": room.status,
        "round_number": gs.round_number,
        "phase": gs.phase,
        "max_rounds": gs.max_rounds,
        "cost_multiplier": gs.cost_multiplier,
        "winner": gs.winner,
        "win_reason": gs.win_reason,
        "paused": room.paused,
        "my_player": my_player_dict,
        "players": [_build_player_summary(p, effective_role) for p in all_pgs],
        "apt_target": _build_target_view(gs, target_card, effective_role),
        "synergy_chain": gs.synergy_chain or [],
        "decks": decks,
        "log": log_entries,
        "pending_actions": await _get_pending_actions(db, gs.id),
        "stats": _build_stats_view(gs),
        "income_breakdown": (gs.stats or {}).get("income_breakdown", {}).get(effective_role, []) if gs.phase == "BUDGET" else [],
        "apt_target_choices": gs.apt_target_choices if effective_role in ("APT", "GM") else None,
    }

    # Spectator metadata
    if is_spectator:
        view["is_spectator"] = True
        view["spectator_follow"] = follow_side or "GLOBAL"

    if effective_role in ("CYREM", "GM"):
        if active_scenario:
            view["active_scenario"] = {
                "id": active_scenario.id,
                "title": active_scenario.title,
                "scenario": active_scenario.scenario,
                "learning_goals": active_scenario.learning_goals,
                "team_actions": active_scenario.team_actions,
                "moderator_actions": active_scenario.moderator_actions,
                "injects": active_scenario.injects,
                "evaluation": active_scenario.evaluation,
            }
        view["cyrem_notes"] = room.cyrem_notes
        view["eval_checklist"] = room.eval_checklist

    return view


def _build_stats_view(gs: GameState) -> dict:
    """Extract frontend-relevant fields from gs.stats."""
    stats = gs.stats or {}
    return {
        "current_event_card": stats.get("current_event_card"),
        "sub_phase": stats.get("sub_phase"),
        "facedown_cards": stats.get("facedown_cards", {}),
        "apt_stalled_rounds": stats.get("apt_stalled_rounds", 0),
        "cards_played_soc": stats.get("cards_played_soc", 0),
        "cards_played_apt": stats.get("cards_played_apt", 0),
        "counters_used": stats.get("counters_used", 0),
        # Active defense buffs (so frontend can display them)
        "negate_next": stats.get("negate_next"),
        "prevent_card_type": stats.get("prevent_card_type"),
        "damage_reduction": stats.get("damage_reduction", 0),
        "damage_reduction_pct": stats.get("damage_reduction_pct", 0),
        "damage_immune": stats.get("damage_immune", False),
        "skip_turn": stats.get("skip_turn"),
        "extra_play": stats.get("extra_play"),
    }


def _lobby_view(room: Room, player: Player) -> dict:
    return {
        "room_code": room.room_code,
        "status": room.status,
        "round_number": 0,
        "phase": "LOBBY" if room.status == "LOBBY" else "LOADING",
        "max_rounds": 8,
        "cost_multiplier": 1.0,
        "winner": None,
        "win_reason": None,
        "paused": False,
        "my_player": {
            "id": str(player.id),
            "name": player.name,
            "role": player.role,
            "points": 0,
            "hand": [],
            "played_cards": [],
            "active_effects": [],
            "insider_triggered": False,
            "switched_to_apt": False,
            "is_host": (player.id == room.host_player_id),
        },
        "players": [
            {
                "id": str(p.id),
                "name": p.name,
                "role": p.role,
                "points": 0,
                "hand_count": 0,
                "connected": p.connected,
                "ready": p.ready,
            }
            for p in room.players
        ],
        "apt_target": None,
        "synergy_chain": [],
        "decks": {},
        "log": [],
        "pending_actions": [],
    }


def _build_my_player(pgs: PlayerGameState, player: Player, is_host: bool = False) -> dict:
    return {
        "id": str(player.id),
        "name": player.name,
        "role": player.role,
        "points": pgs.points,
        "hand": pgs.hand or [],
        "played_cards": pgs.played_cards or [],
        "active_effects": pgs.active_effects or [],
        "insider_triggered": pgs.insider_triggered,
        "switched_to_apt": pgs.switched_to_apt,
        "phase_ready": pgs.phase_ready,
        "is_host": is_host,
    }


def _build_player_summary(pgs: PlayerGameState, viewer_role: str) -> dict:
    """Build player summary — hand contents hidden unless viewer is GM."""
    base = {
        "id": str(pgs.player_id),
        "name": pgs.player.name if pgs.player else "???",
        "role": pgs.player.role if pgs.player else "???",
        "points": pgs.points,
        "hand_count": len(pgs.hand or []),
        "played_cards": pgs.played_cards or [],
        "connected": pgs.player.connected if pgs.player else False,
        "ready": pgs.player.ready if pgs.player else False,
        "phase_ready": pgs.phase_ready,
    }

    # GM sees everything
    if viewer_role == "GM":
        base["hand"] = pgs.hand or []
        base["active_effects"] = pgs.active_effects or []
        base["insider_card_id"] = pgs.insider_card_id
        base["insider_triggered"] = pgs.insider_triggered
        base["switched_to_apt"] = pgs.switched_to_apt

    return base


def _build_target_view(gs: GameState, target_card: Optional[Card], viewer_role: str) -> Optional[dict]:
    """Build APT target view with fog of war for SOC."""
    if not gs.apt_target_card_id or not target_card:
        return None

    stages = parse_stages_from_card(target_card.text or [])

    if viewer_role in ("APT", "GM"):
        # Full visibility
        return {
            "card_id": target_card.id,
            "title": target_card.title,
            "current_stage": gs.apt_target_stage,
            "stages": [
                {
                    "index": s["index"],
                    "name": s["name"],
                    "optional": s["optional"],
                    "done": s["index"] < gs.apt_target_stage,
                    "current": s["index"] == gs.apt_target_stage,
                }
                for s in stages
            ],
            "points_per_stage": target_card.footer,
        }
    elif viewer_role == "SOC":
        # Fog of war: SOC sees stage number but not names (except Stage 0)
        return {
            "card_id": None,
            "title": "APT Ziel – Erkenntnisse",
            "current_stage": gs.apt_target_stage,
            "stages": [
                {
                    "index": s["index"],
                    "name": "???",
                    "optional": False,
                    "done": s["index"] < gs.apt_target_stage,
                    "current": s["index"] == gs.apt_target_stage,
                }
                for s in stages
            ],
            "points_per_stage": None,
        }
    else:
        # CYREM: basic info only
        return {
            "card_id": None,
            "title": "APT-Ziel aktiv",
            "current_stage": gs.apt_target_stage,
            "stages": [],
            "points_per_stage": None,
        }


async def filter_game_log(db: AsyncSession, game_state_id, role: str) -> list[dict]:
    """Get game log entries filtered by player role."""
    result = await db.execute(
        select(GameLog)
        .where(GameLog.game_state_id == game_state_id)
        .order_by(GameLog.timestamp)
    )
    entries = []
    for log in result.scalars().all():
        visible = log.visible_to or []
        if role in visible or not visible:
            entries.append({
                "timestamp": log.timestamp.isoformat() if log.timestamp else "",
                "entry_type": log.entry_type,
                "message": log.message,
            })
    return entries


async def _get_pending_actions(db: AsyncSession, game_state_id) -> list[dict]:
    from app.models.db_models import PendingAction

    result = await db.execute(
        select(PendingAction).where(
            PendingAction.game_state_id == game_state_id,
            PendingAction.resolved == False,
        )
    )
    actions = []
    for pa in result.scalars().all():
        actions.append({
            "id": str(pa.id),
            "action_type": pa.action_type,
            "data": pa.data,
        })
    return actions
