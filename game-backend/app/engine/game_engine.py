import logging
import re
import random
import uuid
import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.engine.counter_system import can_counter, find_counter_card, parse_counter_from_footer
from app.engine.dice import resolve_event_dice, roll_d6
from app.engine.effect_parser import (
    CostMultiplier, DamageBonus, DamageImmunity, DamageReduction, DiscardCard,
    DrawCard, ExtraPlay, NegateNext, PeekDeck, PointChange, PreventCard,
    RemoveCard, RevealCard, SkipTurn, parse_card_effects,
)
from app.ws.broadcaster import manager

logger = logging.getLogger(__name__)
from app.engine.win_checker import (
    check_win,
    get_final_required_stage,
    parse_points_per_stage,
    parse_stages_from_card,
)
from app.models.db_models import (
    Card,
    Deck,
    GameLog,
    GameState,
    PendingAction,
    Player,
    PlayerGameState,
    Room,
)


class GameEngine:
    def __init__(self, db: AsyncSession, settings: Settings):
        self.db = db
        self.settings = settings

    async def setup_game(self, room_id: uuid.UUID) -> GameState:
        """Initialize a new game for the given room."""
        logger.debug("setup_game called for room %s", room_id)
        result = await self.db.execute(
            select(Room).where(Room.id == room_id).options(selectinload(Room.players))
        )
        room = result.scalar_one_or_none()
        if not room:
            raise ValueError("Room not found")

        # Create game state
        logger.debug("Creating GameState for room %s", room_id)
        gs = GameState(
            room_id=room_id,
            round_number=1,
            phase="SETUP",
            max_rounds=self.settings.MAX_ROUNDS,
            stats={"cards_played_soc": 0, "cards_played_apt": 0, "counters_used": 0},
        )
        self.db.add(gs)
        await self.db.flush()
        logger.debug("GameState created with ID %s", gs.id)

        # Create decks from card DB
        logger.debug("Creating decks...")
        await self._create_decks(gs)
        logger.debug("Decks created.")

        # Create player game states
        for player in room.players:
            if player.role == "APT":
                starting_points = self.settings.APT_STARTING_POINTS * 2
            else:
                starting_points = self.settings.SOC_STARTING_POINTS
            
            # GM, CYREM, and SPECTATOR are observers, still create state with 0 points
            if player.role in ("GM", "CYREM", "SPECTATOR"):
                starting_points = 0

            pgs = PlayerGameState(
                game_state_id=gs.id,
                player_id=player.id,
                points=starting_points,
                hand=[],
                played_cards=[],
                active_effects=[],
            )
            self.db.add(pgs)

        await self.db.flush()

        # Deal initial cards
        logger.debug("Dealing initial cards...")
        await self._deal_initial_cards(gs, room.players)
        logger.debug("Initial cards dealt.")

        await self._add_log(gs, "system", "Spiel gestartet", ["SOC", "APT", "GM", "CYREM", "SPECTATOR"])
        await self.db.commit()
        return gs

    async def _create_decks(self, gs: GameState):
        """Create shuffled decks for each card category."""
        categories = ["APT_TARGETS", "APT_TOOLS", "EVENT", "MANAGEMENT", "DEFENSE", "INSIDER", "TOOL"]
        for cat in categories:
            result = await self.db.execute(select(Card.id).where(Card.category == cat))
            card_ids = [row[0] for row in result.fetchall()]
            logger.debug("Category %s found %d cards", cat, len(card_ids))
            random.shuffle(card_ids)
            deck = Deck(game_state_id=gs.id, category=cat, card_ids=card_ids)
            self.db.add(deck)
        await self.db.flush()

    async def _deal_initial_cards(self, gs: GameState, players: list[Player]):
        """Deal starting hands according to rules."""
        apt_player = next((p for p in players if p.role == "APT"), None)
        soc_players = [p for p in players if p.role == "SOC"]

        if apt_player:
            # APT draws 3 target choices
            target_deck = await self._get_deck(gs.id, "APT_TARGETS")
            target_choices = []
            for _ in range(min(3, len(target_deck.card_ids))):
                card_id = self._draw_from_deck(target_deck)
                card = await self.db.get(Card, card_id)
                if card:
                    target_choices.append({
                        "id": card.id,
                        "title": card.title,
                        "text": card.text,
                        "footer": card.footer,
                    })
            gs.apt_target_choices = target_choices

            # APT draws initial hand - NOW 0 cards as per new rules
            apt_pgs = await self._get_player_state(gs.id, apt_player.id)
            # apt_tool_deck = await self._get_deck(gs.id, "APT_TOOLS")
            # for _ in range(min(self.settings.APT_INITIAL_HAND, len(apt_tool_deck.card_ids))):
            #     card_id = self._draw_from_deck(apt_tool_deck)
            #     card = await self.db.get(Card, card_id)
            #     if card:
            #         apt_pgs.hand = [*apt_pgs.hand, self._card_to_hand_item(card)]

            await self._add_log(gs, "apt", "APT wählt sein Ziel (Start mit leerem Deck)", ["APT", "GM"])

        # SOC Lead (first SOC player) - NOW 0 cards
        if soc_players:
            # soc_lead = soc_players[0]
            # soc_lead_pgs = await self._get_player_state(gs.id, soc_lead.id)
            # tool_deck = await self._get_deck(gs.id, "TOOL")
            # for _ in range(min(self.settings.SOC_LEAD_TOOLS, len(tool_deck.card_id))):
            #     card_id = self._draw_from_deck(tool_deck)
            #     card = await self.db.get(Card, card_id)
            #     if card:
            #         soc_lead_pgs.hand = [*soc_lead_pgs.hand, self._card_to_hand_item(card)]

            await self._add_log(
                gs, "soc", "SOC-Team bereitet sich vor (Start mit leerem Deck)", ["SOC", "GM"]
            )

        # Each SOC player draws 1 insider card - NOW 0 cards
        # insider_deck = await self._get_deck(gs.id, "INSIDER")
        # for soc_p in soc_players:
        #     if not insider_deck.card_ids:
        #         break
        #     card_id = self._draw_from_deck(insider_deck)
        #     pgs = await self._get_player_state(gs.id, soc_p.id)
        #     pgs.insider_card_id = card_id
        #     await self._add_log(
        #         gs, "system", f"{soc_p.name} erhält eine Insider-Karte", ["GM"]
        #     )

        await self.db.flush()

    async def apt_choose_target(self, game_state_id: uuid.UUID, player_id: uuid.UUID, target_card_id: str):
        """APT selects one of the two drawn targets."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        choices = gs.apt_target_choices or []
        logger.debug("apt_choose_target called for game %s, player %s", game_state_id, player_id)
        logger.debug("target_card_id received: '%s' (type: %s)", target_card_id, type(target_card_id))
        logger.debug("Available choices: %s", json.dumps(choices))

        chosen = next((c for c in choices if str(c.get("id")) == str(target_card_id)), None)
        if not chosen:
            logger.error("Invalid target choice: %s not in %s", target_card_id, [c.get('id') for c in choices])
            raise ValueError(f"Invalid target choice: {target_card_id}")

        gs.apt_target_card_id = target_card_id
        gs.apt_target_stage = 0
        gs.apt_target_choices = None
        gs.phase = "BUDGET"

        # Reset phase_ready for all players
        all_pgs = await self._get_all_player_states(gs.id)
        for pgs_item in all_pgs:
            pgs_item.phase_ready = False

        await self._add_log(gs, "apt", "APT hat ein Ziel gewählt", ["APT", "GM"])
        await self._start_budget_phase(gs)
        await self.db.commit()

    async def advance_phase(self, game_state_id: uuid.UUID, player_id: uuid.UUID | None = None, force: bool = False) -> dict:
        """Mark a player as ready for the next phase; advance only when all SOC+APT are ready.

        Args:
            game_state_id: The game state to advance.
            player_id: The player signalling readiness. None for GM force-advance.
            force: If True (GM), skip readiness checks and advance immediately.

        Returns:
            dict with 'phase', 'advanced' (bool), and 'phase_ready_players' info.
        """
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        phase_order = ["BUDGET", "EVENT", "ACTION", "CLEANUP"]
        current_idx = phase_order.index(gs.phase) if gs.phase in phase_order else -1

        if current_idx == -1:
            raise ValueError(f"Cannot advance from phase {gs.phase}")

        all_pgs = await self._get_all_player_states(gs.id)

        # If not a force-advance, mark this player as phase_ready
        if not force and player_id:
            my_pgs = next((p for p in all_pgs if p.player_id == player_id), None)
            if my_pgs:
                my_pgs.phase_ready = True
                await self.db.flush()

        # Check if all active players (SOC+APT, accounting for insider switches) are ready
        active_pgs = [
            p for p in all_pgs
            if p.player and (p.player.role in ("SOC", "APT") or p.switched_to_apt)
            and p.player.role not in ("GM", "CYREM")
        ]
        # SPECIAL ACTION PHASE LOGIC (Tick-Tock)
        # Does NOT wait for "all_ready" because turn-based
        if gs.phase == "ACTION" and not force:
            stats = dict(gs.stats or {})
            sub_phase = stats.get("sub_phase", "a")
            
            advanced = False
            
            if sub_phase == "a":
                # SOC is the only one who needs to be ready for 3a -> 3b
                soc_players = [p for p in active_pgs if p.player.role == "SOC"]
                soc_ready = all(p.phase_ready for p in soc_players)
                
                if soc_ready:
                    # Step 3a -> 3b
                    stats["sub_phase"] = "b"
                    gs.stats = stats
                    for p in all_pgs: p.phase_ready = False
                    await self._add_log(gs, "system", "Phase 3b: APT ist am Zug.", ["SOC", "APT", "GM", "CYREM"])
                    await self.db.commit()
                    return {"phase": gs.phase, "sub_phase": "b", "advanced": True}
                else:
                    await self.db.commit()
                    return {"phase": gs.phase, "sub_phase": "a", "advanced": False}

            elif sub_phase == "b":
                # APT needs to be ready to end action phase
                # ONLY APT can advance from Phase 3b to Cleanup (Ending the loop)
                if not player_id: # Force/GM
                     pass
                else:
                    player = await self.db.get(Player, player_id)
                    # Allow APT or Insider-Switched-to-APT
                    is_apt = (player.role == "APT") or next((p for p in active_pgs if p.player_id == player_id and p.switched_to_apt), False)
                    if not is_apt:
                         # SOC pressing ready in 3b — reset the premature flag set above and reject
                         if my_pgs:
                             my_pgs.phase_ready = False
                         await self.db.commit()
                         return {"phase": gs.phase, "sub_phase": "b", "advanced": False}

                apt_players = [p for p in active_pgs if p.player.role == "APT" or p.switched_to_apt]
                apt_ready = all(p.phase_ready for p in apt_players)
                 
                if apt_ready:
                    # Advance Phase standard logic (3b -> Cleanup)
                    for p in all_pgs:
                         p.phase_ready = False

                    next_idx = current_idx + 1
                    if next_idx >= len(phase_order):
                        await self._end_round(gs)
                    else:
                        gs.phase = phase_order[next_idx]
                        await self._start_phase(gs)

                    await self.db.commit()
                    return {"phase": gs.phase, "advanced": True}
                else:
                    await self.db.commit()
                    return {"phase": gs.phase, "sub_phase": "b", "advanced": False}

            elif sub_phase == "c":
                # SOC needs to be ready to finish defense (SKIP)
                soc_players = [p for p in active_pgs if p.player.role == "SOC"]
                soc_ready = all(p.phase_ready for p in soc_players)
                
                if soc_ready:
                    # Skip defense -> resolve effects -> back to b
                    await self._resolve_action_subphase_d(gs, all_pgs)
                    await self.db.commit()
                    return {"phase": gs.phase, "sub_phase": "b", "advanced": True}
                else:
                    await self.db.commit()
                    return {"phase": gs.phase, "sub_phase": "c", "advanced": False}
        
        # STANDARD PHASE LOGIC (Lock-step for Budget, Event, Cleanup)
        all_ready = force or all(p.phase_ready for p in active_pgs)

        if all_ready:
            # Enforce hand limit before leaving CLEANUP
            if gs.phase == "CLEANUP":
                for p in active_pgs:
                    if len(p.hand or []) > self.settings.HAND_LIMIT:
                        p.phase_ready = False
                        await self.db.commit()
                        player_name = p.player.name if p.player else "?"
                        raise ValueError(
                            f"{player_name} hat noch {len(p.hand)} Karten (max {self.settings.HAND_LIMIT}). Bitte zuerst abwerfen."
                        )

            # Reset phase_ready for all players
            for p in all_pgs:
                p.phase_ready = False

            next_idx = current_idx + 1
            if next_idx >= len(phase_order):
                await self._end_round(gs)
            else:
                # If we are leaving the EVENT phase, clear the event card
                if gs.phase == "EVENT":
                    stats = dict(gs.stats or {})
                    if "current_event_card" in stats:
                        del stats["current_event_card"]
                        gs.stats = stats

                gs.phase = phase_order[next_idx]
                await self._start_phase(gs)

            await self.db.commit()
            return {"phase": gs.phase, "advanced": True}

        await self.db.commit()
        return {"phase": gs.phase, "advanced": False}

    async def _start_phase(self, gs: GameState):
        """Initialize a new phase."""
        if gs.phase == "BUDGET":
            await self._start_budget_phase(gs)
        elif gs.phase == "EVENT":
            await self._start_event_phase(gs)
        elif gs.phase == "ACTION":
            stats = dict(gs.stats or {})
            stats["sub_phase"] = "a"  # Start with SOC Pre-Action (Face-down)
            stats["facedown_cards"] = {}
            gs.stats = stats
            await self._add_log(gs, "system", "Phase 3a: SOC bereitet sich vor (Karten verdeckt legen)", ["SOC", "APT", "GM", "CYREM"])
        elif gs.phase == "CLEANUP":
            await self._start_cleanup_phase(gs)

    async def _start_event_phase(self, gs: GameState):
        """Draw a random event card and apply its effects."""
        # Categories: Event, Insider, Management (BUG merged into INSIDER)
        categories = ["EVENT", "INSIDER", "MANAGEMENT"]
        category = random.choice(categories)
        deck = await self._get_deck(gs.id, category)
        if not deck.card_ids:
            await self._recycle_played_cards(gs, deck, category)

        if deck.card_ids:
            card_id = self._draw_from_deck(deck)
            card = await self.db.get(Card, card_id)
            if card:
                card_item = self._card_to_hand_item(card)
                stats = dict(gs.stats or {})
                stats["current_event_card"] = card_item
                gs.stats = stats

                await self._add_log(
                    gs, "system",
                    f"Zufälliges Ereignis ({category}): \"{card.title}\"",
                    ["SOC", "APT", "GM", "CYREM"]
                )

                # Check for dice roll requirement
                if card.dice_effect:
                    # One random player gets to roll (for animation sync/turn-blocking)
                    all_states = await self._get_all_player_states(gs.id)
                    eligible = [p for p in all_states if p.player and p.player.role in ("SOC", "APT")]
                    roller = random.choice(eligible) if eligible else None

                    pa = PendingAction(
                        game_state_id=gs.id,
                        action_type="dice_roll",
                        data={
                            "card": card_item,
                            "played_by": str(roller.player_id) if roller else None,
                            "is_event_phase": True,
                        },
                    )
                    self.db.add(pa)
                    await self._add_log(gs, "system", f"Würfelwurf erforderlich! {roller.player.name if roller else ''} ist am Zug.", ["SOC", "APT", "GM", "CYREM"])
                else:
                    # Auto-apply effects for non-dice cards
                    await self._apply_event_phase_card(gs, card_item, category)

    async def _apply_event_phase_card(self, gs: GameState, card: dict, category: str):
        """Apply effects of non-dice cards drawn during event phase."""
        effects_parsed = parse_card_effects(
            card.get("text", []), card.get("cost"), card.get("effects")
        )
        stats = dict(gs.stats or {})

        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, None, effect)
            elif isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
            elif isinstance(effect, SkipTurn):
                stats["skip_turn"] = effect.target
            elif isinstance(effect, DrawCard):
                # Give drawn card to a random eligible player
                all_states = await self._get_all_player_states(gs.id)
                eligible = [p for p in all_states if p.player and p.player.role in ("SOC", "APT")]
                if eligible:
                    target_pgs = random.choice(eligible)
                    await self._apply_draw_card(gs, target_pgs, effect.count, effect.from_category)

        gs.stats = stats

        # Log effect summary
        cost = card.get("cost", 0)
        if cost > 0:
            await self._add_log(
                gs, "system",
                f"Ereignis-Effekt: SOC verliert {cost} Punkte",
                ["SOC", "APT", "GM", "CYREM"],
            )
        elif cost < 0:
            await self._add_log(
                gs, "system",
                f"Ereignis-Effekt: SOC gewinnt {abs(cost)} Punkte",
                ["SOC", "APT", "GM", "CYREM"],
            )

    async def _start_budget_phase(self, gs: GameState):
        """Distribute income to all players, tracking income sources."""
        player_states = await self._get_all_player_states(gs.id)
        stats = dict(gs.stats or {})
        income_breakdown = {}

        for pgs in player_states:
            player = await self.db.get(Player, pgs.player_id)
            if not player:
                continue

            is_soc = player.role == "SOC" and not pgs.switched_to_apt
            is_apt = player.role == "APT" or pgs.switched_to_apt
            if not is_soc and not is_apt:
                continue

            role_key = "SOC" if is_soc else "APT"
            base_income = self.settings.SOC_INCOME if is_soc else self.settings.APT_INCOME
            sources = [{"label": "Basis-Einkommen", "amount": base_income}]

            # Bonus from active effects (cards that grant recurring income)
            for eff in (pgs.active_effects or []):
                eff_text = " ".join(eff.get("text", []))
                # Check for recurring income patterns like "+N Punkte pro Runde"
                m = re.search(r"\+(\d+)\s+Punkte?\s+pro\s+Runde", eff_text)
                if m:
                    bonus = int(m.group(1))
                    sources.append({"label": eff.get("title", "Karte"), "amount": bonus})

            total = sum(s["amount"] for s in sources)
            pgs.points += total
            income_breakdown[role_key] = sources

            log_role = "soc" if is_soc else "apt"
            vis = ["SOC", "GM", "CYREM"] if is_soc else ["APT", "GM", "CYREM"]
            detail = ", ".join(f"{s['label']}: +{s['amount']}" for s in sources)
            await self._add_log(gs, log_role, f"{player.name} erhält +{total} Einkommen ({detail})", vis)

        stats["income_breakdown"] = income_breakdown
        stats["stage_advanced_this_round"] = False  # Reset stage advancement limit
        stats["free_cards_played_soc"] = 0  # Reset free card limit
        stats["free_cards_played_apt"] = 0
        gs.stats = stats
        await self._add_log(gs, "system", f"Runde {gs.round_number} – Budget-Phase", ["SOC", "APT", "GM", "CYREM"])
        await self.db.flush()

    async def _start_cleanup_phase(self, gs: GameState):
        """Reset round-specific state."""
        gs.cost_multiplier = 1.0
        gs.synergy_chain = []

        # Clear round-scoped effects
        stats = dict(gs.stats or {})
        stats.pop("skip_turn", None)
        stats.pop("extra_play", None)
        stats.pop("damage_bonus", None)
        gs.stats = stats

        # Resolve unresolved pending actions
        result = await self.db.execute(
            select(PendingAction).where(
                PendingAction.game_state_id == gs.id,
                PendingAction.resolved == False,
            )
        )
        for pa in result.scalars().all():
            pa.resolved = True

        await self._add_log(gs, "system", "Cleanup-Phase gestartet", ["SOC", "APT", "GM", "CYREM"])
        await self.db.flush()

    async def _end_round(self, gs: GameState):
        """End current round and start a new one (or end the game)."""
        # Track consecutive rounds where APT didn't advance
        stats = dict(gs.stats or {})
        if stats.get("stage_advanced_this_round"):
            stats["apt_stalled_rounds"] = 0
        else:
            stats["apt_stalled_rounds"] = stats.get("apt_stalled_rounds", 0) + 1
        gs.stats = stats

        # Check win conditions
        player_states = await self._get_all_player_states(gs.id)
        target_card = await self.db.get(Card, gs.apt_target_card_id) if gs.apt_target_card_id else None
        decks = await self._get_deck_counts(gs.id)
        win = check_win(gs, player_states, target_card, decks=decks)

        if win:
            await self._apply_insider_penalties(gs, player_states)
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            await self._add_log(
                gs, "system",
                f"Spiel beendet! {win[0]} gewinnt ({win[1]})",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return

        if gs.round_number >= gs.max_rounds:
            await self._apply_insider_penalties(gs, player_states)
            # Re-check win after insider penalties (SOC might now be at 0)
            win = check_win(gs, player_states, target_card, decks=decks)
            gs.phase = "GAME_OVER"
            if win:
                gs.winner = win[0]
                gs.win_reason = win[1]
            else:
                gs.winner = "SOC"
                gs.win_reason = "survived_all_rounds"
            await self._add_log(
                gs, "system",
                f"Spiel beendet! {gs.winner} gewinnt ({gs.win_reason})",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return

        gs.round_number += 1
        gs.phase = "BUDGET"
        gs.cost_multiplier = 1.0
        gs.synergy_chain = []
        await self._start_budget_phase(gs)

    async def buy_card(
        self, game_state_id: uuid.UUID, player_id: uuid.UUID, category: str
    ) -> dict:
        """Buy a card from the shop."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")
        if gs.phase not in ["BUDGET", "SHOP"]:
            raise ValueError("Kartenkauf nur in der BUDGET- oder SHOP-Phase möglich")

        player = await self.db.get(Player, player_id)
        if not player:
            raise ValueError("Player not found")

        pgs = await self._get_player_state(gs.id, player_id)

        # Validate role can buy this category
        self._validate_shop_access(player.role, pgs.switched_to_apt, category)

        # Enforce Hand Limit (Anti-Hoarding)
        if len(pgs.hand) >= self.settings.HAND_LIMIT:
            raise ValueError(f"Hand voll! Du hast bereits {len(pgs.hand)} Karten (Max: {self.settings.HAND_LIMIT}). Spiele oder wirf Karten ab.")

        # Calculate cost - FREE SHOP UPDATE
        # base_cost = self.settings.SHOP_COSTS.get(category, 0)
        # actual_cost = int(base_cost * gs.cost_multiplier)
        actual_cost = 0

        # if pgs.points < actual_cost:
        #    raise ValueError(f"Nicht genug Punkte ({pgs.points} < {actual_cost})")

        # Draw from deck
        deck = await self._get_deck(gs.id, category)
        if not deck.card_ids:
            # Recycle played cards of this category back into the deck
            await self._recycle_played_cards(gs, deck, category)
            if not deck.card_ids:
                raise ValueError(f"Stapel {category} ist leer – keine Karten mehr verfügbar")

        card_id = self._draw_from_deck(deck)

        card = await self.db.get(Card, card_id)
        if not card:
            raise ValueError("Card not found in DB")

        pgs.points -= actual_cost
        pgs.hand = [*pgs.hand, self._card_to_hand_item(card)]

        await self._add_log(
            gs,
            "soc" if player.role == "SOC" and not pgs.switched_to_apt else "apt",
            f"{player.name} kauft 1x {category}",
            ["SOC", "APT", "GM", "CYREM"] if player.role == "GM" else
            (["SOC", "GM"] if player.role == "SOC" else ["APT", "GM"]),
        )

        # Check win after point change
        card_result = self._card_to_hand_item(card)
        all_player_states = await self._get_all_player_states(gs.id)
        target_card = await self.db.get(Card, gs.apt_target_card_id) if gs.apt_target_card_id else None
        decks = await self._get_deck_counts(gs.id)
        win = check_win(gs, all_player_states, target_card, decks=decks)
        if win:
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            card_result["game_over"] = {"winner": win[0], "reason": win[1]}

        await self.db.commit()
        return card_result

    def _validate_shop_access(self, role: str, switched_to_apt: bool, category: str):
        """Validate that a player role can buy from the given category."""
        effective_role = "APT" if switched_to_apt else role

        soc_categories = {"DEFENSE", "TOOL"}
        apt_categories = {"APT_TOOLS", "INSIDER"}

        if effective_role == "SOC" and category not in soc_categories:
            raise ValueError(f"SOC kann keine {category}-Karten kaufen")
        if effective_role == "APT" and category not in apt_categories:
            raise ValueError(f"APT kann keine {category}-Karten kaufen")
        if effective_role in ("GM", "CYREM"):
            raise ValueError("Beobachter können keine Karten kaufen")

    async def play_card(
        self, game_state_id: uuid.UUID, player_id: uuid.UUID, card_instance_id: str
    ) -> dict:
        """Play a card from hand."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")
        if gs.phase != "ACTION":
            raise ValueError("Karten können nur in der Action-Phase gespielt werden")
        
        player = await self.db.get(Player, player_id)
        pgs = await self._get_player_state(gs.id, player_id)

        sub_phase = (gs.stats or {}).get("sub_phase", "a")
        is_apt = player.role == "APT" or pgs.switched_to_apt

        # Check skip_turn enforcement
        skip_target = (gs.stats or {}).get("skip_turn")
        if skip_target:
            if skip_target == "SOC" and not is_apt:
                raise ValueError("SOC muss diese Runde aussetzen!")
            if skip_target == "APT" and is_apt:
                raise ValueError("APT muss diese Runde aussetzen!")

        if sub_phase == "a":
            if not is_apt:
                raise ValueError("In Phase 3a musst du deine Karten verdeckt legen.")
            else:
                raise ValueError("In Phase 3a legt SOC verdeckt. Bitte warten.")
        if sub_phase == "b" and not is_apt:
            raise ValueError("In Phase 3b ist nur APT am Zug.")
        if sub_phase == "c" and is_apt:
            raise ValueError("In Phase 3c reagiert SOC.")
        if sub_phase == "c" and not is_apt:
            # SOC Response Phase - Playing a card here is the response.
            pass

        # Find card in hand
        card_in_hand = None
        card_index = -1
        for i, c in enumerate(pgs.hand):
            if c.get("instance_id") == card_instance_id:
                card_in_hand = c
                card_index = i
                break

        if card_in_hand is None:
            raise ValueError("Karte nicht in der Hand")

        if card_in_hand.get("category") == "APT_TARGETS":
            raise ValueError("Zielkarten können nicht gespielt werden")

        # Check if player can afford the card
        base_cost = card_in_hand.get("cost", 0)
        # Apply cost modifiers
        cost_multiplier = gs.cost_multiplier
        # Future: Add dynamic cost modifiers from gs.stats if needed
        actual_cost = int(base_cost * cost_multiplier)

        if pgs.points < actual_cost:
            raise ValueError(f"Nicht genug Punkte ({pgs.points} < {actual_cost})")
        
        # Deduct cost
        pgs.points -= actual_cost
        
        # Enforce Free Card Limit (Max 2 per round per side)
        is_apt_side = player.role == "APT" or pgs.switched_to_apt
        side_key = "free_cards_played_apt" if is_apt_side else "free_cards_played_soc"
        
        if actual_cost == 0:
            stats = dict(gs.stats or {})
            played_count = stats.get(side_key, 0)
            if played_count >= 2:
                raise ValueError(f"Limit erreicht: Nur 2 kostenlose Karten pro Runde erlaubt.")
            stats[side_key] = played_count + 1
            gs.stats = stats

        # Remove from hand
        new_hand = list(pgs.hand)
        new_hand.pop(card_index)
        pgs.hand = new_hand

        # Add to played cards
        pgs.played_cards = [*pgs.played_cards, card_in_hand]

        # Route to handler by category
        category = card_in_hand.get("category", "")
        result = {"card": card_in_hand, "effects": []}

        if category == "APT_TOOLS":
            # Check for SOC face-down cards (Auto-Reveal with matching)
            stats = dict(gs.stats or {})
            fd_map = dict(stats.get("facedown_cards", {}))
            
            # Extract required counter from APT tool footer
            counter_name = parse_counter_from_footer(card_in_hand.get("footer", ""))
            
            match_found = False
            if counter_name:
                for pid, facedown_cards in fd_map.items():
                    # Check if any card in this player's face-down list can counter
                    matching_card = find_counter_card(facedown_cards, counter_name)
                    if matching_card:
                        # Found a match! Reveal and neutralize.
                        # Remove the specific matching instance
                        new_facedown = [c for c in facedown_cards if c.get("instance_id") != matching_card.get("instance_id")]
                        
                        # Update the map
                        if new_facedown:
                            fd_map[pid] = new_facedown
                        else:
                            del fd_map[pid]
                            
                        stats["facedown_cards"] = fd_map
                        gs.stats = stats
                        
                        # Log the event
                        await self._add_log(
                            gs, "system", 
                            f"AUTOREVEAL: '{matching_card.get('title')}' wurde aufgedeckt! APT-Angriff '{card_in_hand.get('title')}' neutralisiert.", 
                            ["SOC", "APT", "GM", "CYREM"]
                        )
                        match_found = True
                        break  # Only one auto-reveal per attack
            
            if match_found:
                # Attack neutralized, return result early
                # Note: APT card is already popped from hand and added to played_cards above
                await self.db.commit()
                return result
                
            else:
                # NO Face-down cards -> Normal APT Attack
                result = await self._play_apt_tool(gs, pgs, player, card_in_hand)
                
                # Transition b -> c (SOC Response)
                if (gs.stats or {}).get("sub_phase") == "b":
                     stats = dict(gs.stats or {})
                     # Check for "extra_play"
                     extra_play_pid = stats.get("extra_play")
                     if extra_play_pid == str(player.id):
                         # APT has extra play! Stay in sub_phase b
                         stats.pop("extra_play", None)
                         gs.stats = stats
                         await self._add_log(gs, "system", f"{player.name} hat einen Extrazug!", ["SOC", "APT", "GM", "CYREM"])
                     else:
                         stats["sub_phase"] = "c"
                         stats["last_attack_pa"] = result.get("pa_id") # Store PA/Effect context
                         gs.stats = stats
                         # Reset phase_ready for all players on b→c transition
                         all_pgs = await self._get_all_player_states(gs.id)
                         for p in all_pgs:
                             p.phase_ready = False
                         await self._add_log(gs, "system", "Phase 3c: SOC am Zug (Reaktion)", ["SOC", "APT", "GM", "CYREM"])
        elif category == "EVENT":
            result = await self._play_event(gs, pgs, player, card_in_hand)
        elif category == "DEFENSE":
            result = await self._play_defense(gs, pgs, player, card_in_hand)
        elif category == "MANAGEMENT":
            result = await self._play_management(gs, pgs, player, card_in_hand)
        elif category == "INSIDER":
            result = await self._play_insider(gs, pgs, player, card_in_hand)
        elif category == "TOOL":
            result = await self._play_tool(gs, pgs, player, card_in_hand)
        else:
            await self._add_log(gs, "system", f"{player.name} spielt {card_in_hand.get('title')}", ["SOC", "APT", "GM"])

        # Update stats
        stats = dict(gs.stats or {})
        role_key = "cards_played_apt" if (player.role == "APT" or pgs.switched_to_apt) else "cards_played_soc"
        stats[role_key] = stats.get(role_key, 0) + 1
        gs.stats = stats

        # Check win
        player_states = await self._get_all_player_states(gs.id)
        target_card = await self.db.get(Card, gs.apt_target_card_id) if gs.apt_target_card_id else None
        active_role = "APT" if (player.role == "APT" or pgs.switched_to_apt) else "SOC"
        decks = await self._get_deck_counts(gs.id)
        win = check_win(gs, player_states, target_card, active_role, decks=decks)
        if win:
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            result["game_over"] = {"winner": win[0], "reason": win[1]}

        await self.db.commit()
        return result

    async def activate_facedown_card(self, game_state_id: uuid.UUID, player_id: uuid.UUID, card_instance_id: str) -> dict:
        """SOC activates a previously placed face-down card."""
        gs = await self.db.get(GameState, game_state_id)
        if gs.phase != "ACTION" or (gs.stats or {}).get("sub_phase") != "c":
            raise ValueError("Karten aktivieren nur in Phase 3c möglich")
            
        player = await self.db.get(Player, player_id)
        pgs = await self._get_player_state(gs.id, player_id)
        
        # Find card in facedown list
        stats = dict(gs.stats or {})
        fd = dict(stats.get("facedown_cards", {}))
        pid_str = str(player_id)
        p_fd = list(fd.get(pid_str, []))
        
        card_to_activate = None
        for i, c in enumerate(p_fd):
            if c.get("instance_id") == card_instance_id:
                card_to_activate = p_fd.pop(i)
                break
        
        if not card_to_activate:
            raise ValueError("Karte nicht unter den verdeckten Karten gefunden")
            
        # Update facedown storage
        fd[pid_str] = p_fd
        stats["facedown_cards"] = fd
        gs.stats = stats
        
        # Add to played cards
        pgs.played_cards = [*pgs.played_cards, card_to_activate]
        
        # Resolve card (Defense or Tool)
        cat = card_to_activate.get("category")
        result = {"card": card_to_activate, "effects": []}
        if cat == "DEFENSE":
            result = await self._play_defense(gs, pgs, player, card_to_activate)
        elif cat == "TOOL":
            result = await self._play_tool(gs, pgs, player, card_to_activate)
        
        await self._add_log(gs, "soc", f"SOC aktiviert verdeckte Karte: {card_to_activate.get('title')}", ["SOC", "APT", "GM", "CYREM"])
        
        # Broadcast the revealed card to all players
        room = await self.db.get(Room, gs.room_id)
        if room:
             await manager.broadcast_event(room.room_code, "card_revealed", {
                "player_id": str(player_id),
                "card": card_to_activate
             })
        
        await self.db.commit()
        return result

    async def play_card_facedown(self, game_state_id: uuid.UUID, player_id: uuid.UUID, card_instance_id: str) -> dict:
        """SOC plays a card face-down during Phase 3a."""
        gs = await self.db.get(GameState, game_state_id)
        if gs.phase != "ACTION" or (gs.stats or {}).get("sub_phase") != "a":
            raise ValueError("Verdecktes Legen nur in Phase 3a möglich")
            
        player = await self.db.get(Player, player_id)
        if player.role != "SOC":
            raise ValueError("Nur SOC kann Karten verdeckt legen")
            
        pgs = await self._get_player_state(gs.id, player_id)
        
        # Find and remove from hand (cost is 0 for now, paid when activated? No, user says 'decide to play')
        # Usually cost is paid when played. 
        card_in_hand = None
        card_index = -1
        for i, c in enumerate(pgs.hand):
            if c.get("instance_id") == card_instance_id:
                card_in_hand = c
                card_index = i
                break
        if not card_in_hand:
            raise ValueError("Karte nicht in der Hand")

        if card_in_hand.get("category") not in ("TOOL", "DEFENSE"):
            raise ValueError("Nur TOOL- oder DEFENSE-Karten dürfen verdeckt gelegt werden!")
            
        # Check and pay cost
        base_cost = card_in_hand.get("cost", 0)
        # Apply cost multiplier
        cost = int(base_cost * gs.cost_multiplier)
        
        if pgs.points < cost:
             raise ValueError(f"Nicht genug Punkte ({pgs.points}/{cost})")
        
        pgs.points -= cost

        # Remove from hand
        new_hand = list(pgs.hand)
        new_hand.pop(card_index)
        pgs.hand = new_hand
        
        # Store in facedown_cards
        stats = dict(gs.stats or {})
        fd = dict(stats.get("facedown_cards", {}))
        pid_str = str(player_id)
        p_fd = list(fd.get(pid_str, []))
        p_fd.append(card_in_hand)
        fd[pid_str] = p_fd
        stats["facedown_cards"] = fd
        gs.stats = stats
        
        await self._add_log(
            gs, "soc", 
            f"{player.name} hat eine Karte verdeckt gelegt. (DEBUG: Pts={pgs.points})", 
            ["SOC", "GM", "CYREM"]
        )
        await self._add_log(
            gs, "system", 
            f"SOC hat eine Karte verdeckt gelegt.", 
            ["APT"]
        )
        
        await self.db.commit()
        return {"success": True}

    async def use_emergency_credit(self, game_state_id: uuid.UUID, player_id: uuid.UUID) -> dict:
        """SOC once-per-game emergency credit: reset to 40 pts, discard hand to 1 card."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        player = await self.db.get(Player, player_id)
        pgs = await self._get_player_state(gs.id, player_id)

        # Restricted to SOC
        if player.role != "SOC":
            raise ValueError("Notfall-Kreditlinie ist nur für SOC verfügbar.")

        stats = dict(gs.stats or {})
        used_players = stats.get("emergency_credit_used", [])
        if str(player_id) in used_players:
            raise ValueError("Kreditlinie bereits in diesem Spiel genutzt.")

        # Execute mechanic
        pgs.points = 40
        
        # Discard hand to 1
        original_count = len(pgs.hand)
        if original_count > 1:
            # Keep first card, discard rest (or first random one)
            pgs.hand = [pgs.hand[0]]
        
        # Mark as used
        used_players.append(str(player_id))
        stats["emergency_credit_used"] = used_players
        gs.stats = stats

        await self._add_log(
            gs, "soc",
            f"{player.name} nutzt die Notfall-Kreditlinie: Punkte auf 40 zurückgesetzt, {original_count - 1 if original_count > 1 else 0} Karten abgeworfen.",
            ["SOC", "APT", "GM", "CYREM"]
        )

        await self.db.commit()
        return {"points": pgs.points, "hand_size": len(pgs.hand)}

    async def _play_apt_tool(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing an APT tool card."""
        tool_class = card.get("tool_class")
        requires_stage = card.get("requires_target_stage", 0) or 0

        if gs.apt_target_stage < requires_stage:
            raise ValueError(
                f"Benötigt Stage {requires_stage}, aktuelle Stage: {gs.apt_target_stage}"
            )

        # Check for PreventCard defense against APT_TOOLS
        stats = dict(gs.stats or {})
        prevent = stats.get("prevent_card_type")
        if prevent and prevent == "APT_TOOLS":
            stats.pop("prevent_card_type", None)
            gs.stats = stats
            await self._add_log(
                gs, "defense",
                f"APT-Tool \"{card.get('title')}\" wurde durch aktive Verteidigung verhindert!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "prevented"}]}

        # Check for NegateNext defense against APT_TOOLS
        negate = stats.get("negate_next")
        if negate and negate in ("APT_TOOLS", None):
            stats.pop("negate_next", None)
            gs.stats = stats
            await self._add_log(
                gs, "defense",
                f"APT-Tool \"{card.get('title')}\" wurde durch Negation aufgehoben!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "negated"}]}

        current_stage = gs.apt_target_stage
        target_stage = None
        if tool_class == "RECON" and current_stage == 0:
            target_stage = 1
        elif tool_class == "LATERAL" and current_stage == 1:
            target_stage = 2
        elif tool_class == "IMPACT" and current_stage >= 2:
            # Check max stage
            if gs.apt_target_card_id:
                target_card = await self.db.get(Card, gs.apt_target_card_id)
                if target_card:
                    stages = parse_stages_from_card(target_card.text or [])
                    max_stage = max((s["index"] for s in stages), default=0)
                    if current_stage < max_stage:
                        target_stage = current_stage + 1

        # Parse ALL effects (including cost-based fallback)
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"), card.get("effects"))
        
        damage_total = 0
        other_effects_to_apply = []
        result_effects_log = []

        for effect in effects_parsed:
            # Separate damage to SOC from other effects
            if isinstance(effect, PointChange) and effect.target == "SOC" and effect.amount < 0:
                damage_total += abs(effect.amount)
            else:
                other_effects_to_apply.append(effect)

        # Apply Defenses to Damage
        if damage_total > 0:
            # Check for DamageImmunity
            if stats.get("damage_immune"):
                damage_total = 0
                stats.pop("damage_immune", None)
                gs.stats = stats
                await self._add_log(gs, "defense", "Schadensimmunität aktiv – kein Punktverlust!", ["SOC", "APT", "GM", "CYREM"])

            # Check for DamageReduction
            reduction = stats.get("damage_reduction", 0)
            if reduction > 0 and damage_total > 0:
                damage_total = max(0, damage_total - reduction)
                stats["damage_reduction"] = 0
                gs.stats = stats
                await self._add_log(gs, "defense", f"Schadensreduktion: -{reduction} Punkte Schaden", ["SOC", "APT", "GM", "CYREM"])

            # Check for percent-based reduction
            reduction_pct = stats.get("damage_reduction_pct", 0)
            if reduction_pct > 0 and damage_total > 0:
                damage_total = int(damage_total * (100 - reduction_pct) / 100)
                stats["damage_reduction_pct"] = 0
                gs.stats = stats

        # Apply final damage to SOC players
        if damage_total > 0:
            soc_states = await self._get_soc_player_states(gs.id)
            if soc_states:
                for soc_pgs in soc_states:
                    soc_pgs.points = max(0, soc_pgs.points - damage_total)
            result_effects_log.append({"type": "point_change", "target": "SOC", "amount": -damage_total})

        # Apply other effects
        for effect in other_effects_to_apply:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects_log.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects_log.extend(draw_result)
            elif isinstance(effect, RevealCard):
                await self._apply_reveal(gs, player)
                result_effects_log.append({"type": "reveal", "target": effect.target})
            elif isinstance(effect, ExtraPlay):
                stats = dict(gs.stats or {})
                stats["extra_play"] = str(player.id)
                gs.stats = stats
                result_effects_log.append({"type": "extra_play", "target": effect.target})
            elif isinstance(effect, DiscardCard):
                result_effects_log.append({"type": "discard", "target": effect.target, "card_type": effect.card_type})
                await self._apply_forced_discard(gs, effect)
            elif isinstance(effect, PeekDeck):
                logger.warning("PeekDeck effect on APT tool not yet implemented, skipping")
            elif isinstance(effect, RemoveCard):
                removed = await self._apply_remove_card(gs, effect.card_type, effect.count)
                result_effects_log.append({"type": "remove_card", "card_type": effect.card_type, "removed": removed})


        # Track synergy chain and check for completed chain bonus
        synergy_bonus = 0
        if tool_class:
            chain = list(gs.synergy_chain or [])
            chain.append(tool_class)
            gs.synergy_chain = chain

            # Check for completed RECON→LATERAL→IMPACT chain
            if self._check_synergy_complete(chain):
                synergy_bonus = self.settings.SYNERGY_BONUS
                pgs.points += synergy_bonus
                # Reset chain for next potential chain
                gs.synergy_chain = []
                await self._add_log(
                    gs, "apt",
                    f"Synergie-Kette komplett (RECON→LATERAL→IMPACT)! APT erhält +{synergy_bonus} Bonus",
                    ["SOC", "APT", "GM", "CYREM"],
                )

            if target_stage:
                # Store target_stage in counter window instead of immediate advancement
                pass

        # Create counter window (passing target_stage if any)
        await self._create_counter_window(gs, card, player, target_stage=target_stage)

        await self._add_log(
            gs, "apt",
            f"APT spielt \"{card.get('title')}\" – SOC verliert {damage_total} Punkte",
            ["SOC", "APT", "GM", "CYREM"],
        )
        
        if synergy_bonus:
            result_effects_log.append({"type": "synergy_bonus", "amount": synergy_bonus})
            
        if target_stage:
             result_effects_log.append({"type": "potential_stage_advance", "stage": target_stage})

        await self.db.commit()
        return {"card": card, "effects": result_effects_log}

    async def _apply_draw_card(
        self, gs: GameState, pgs: PlayerGameState, count: int, category_override: Optional[str] = None
    ) -> list[dict]:
        """Draw cards as an effect."""
        drawn_cards = []
        player = await self.db.get(Player, pgs.player_id)
        if not player:
            return []

        # Determine target deck
        # If override is present, use it. Otherwise guess based on role.
        target_category = category_override
        if not target_category:
            if player.role == "SOC" and not pgs.switched_to_apt:
                target_category = "TOOL"
            else:
                target_category = "APT_TOOLS"

        try:
            deck = await self._get_deck(gs.id, target_category)
            for _ in range(count):
                if not deck.card_ids:
                     # Attempt recycle
                    await self._recycle_played_cards(gs, deck, target_category)
                    
                if deck.card_ids:
                    card_id = self._draw_from_deck(deck)
                    card = await self.db.get(Card, card_id)
                    if card:
                        pgs.hand = [*pgs.hand, self._card_to_hand_item(card)]
                        drawn_cards.append(self._card_to_hand_item(card))
        except ValueError:
            # Deck not found or empty
            pass
        
        if drawn_cards:
            role_name = "apt" if (player.role == "APT" or pgs.switched_to_apt) else "soc"
            await self._add_log(
                gs, role_name,
                f"{player.name} zieht {len(drawn_cards)} Karte(n) aus dem {target_category}-Stapel",
                ["SOC", "APT", "GM", "CYREM"]
            )
            
        return [{"type": "draw_card", "count": len(drawn_cards), "category": target_category}]

    async def _play_event(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing an event card — triggers dice roll."""
        # Check for NegateNext defense against EVENT
        stats = dict(gs.stats or {})
        negate = stats.get("negate_next")
        if negate and negate in ("EVENT", None):
            stats.pop("negate_next", None)
            gs.stats = stats
            await self._add_log(
                gs, "system",
                f"Event \"{card.get('title')}\" wurde durch Negation aufgehoben!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "negated"}]}

        cost = card.get("cost", 0)

        # Apply ongoing damage reduction from Asset Inventory Scanner
        ongoing_red = stats.get("damage_reduction_ongoing", 0)
        if ongoing_red > 0 and cost > 0:
            cost = max(0, cost - ongoing_red)

        if card.get("dice_effect"):
            pa = PendingAction(
                game_state_id=gs.id,
                action_type="dice_roll",
                data={
                    "card": card,
                    "played_by": str(player.id),
                    "base_cost": cost,
                },
            )
            self.db.add(pa)
            await self._add_log(
                gs, "system",
                f"{player.name} spielt \"{card.get('title')}\" – Würfel wird benötigt",
                ["SOC", "APT", "GM", "CYREM"],
            )
            await self.db.commit()
            return {"card": card, "effects": [{"type": "dice_needed"}], "pending_dice": True}

        # Handle effects for non-dice events
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"), card.get("effects"))
        result_effects = []

        # If we have structured effects or parsed effects, we prefer them
        # BUT we must avoid double-counting SOC point changes if they are derived from cost.
        # parse_card_effects falls back to PointChange(SOC, -cost) if no effects found.
        # To be safe, we apply all parsed effects.
        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                stats = dict(gs.stats or {})
                stats["skip_turn"] = effect.target
                gs.stats = stats
                result_effects.append({"type": "skip_turn", "target": effect.target})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)

        await self._add_log(
            gs, "apt" if player.role == "APT" else "soc",
            f"{player.name} spielt \"{card.get('title')}\"",
            ["SOC", "APT", "GM", "CYREM"],
        )
        await self.db.commit()
        return {"card": card, "effects": result_effects}

    async def _play_defense(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a defense card — SOC gains points."""
        # Cost is already handled in play_card (pgs.points -= cost, where cost is negative -> gain).
        # We only need to handle any additional effects.
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"), card.get("effects"))
        result_effects = []

        # The card cost was already deducted in play_card(). parse_card_effects
        # may produce a PointChange(SOC, +cost) from text or the cost-fallback.
        # Skip the first such effect to avoid double-counting.
        card_cost = abs(card.get("cost", 0))
        cost_effect_skipped = False

        for effect in effects_parsed:
            if (
                not cost_effect_skipped
                and isinstance(effect, PointChange)
                and effect.target == "SOC"
                and effect.amount == card_cost
                and card_cost > 0
            ):
                cost_effect_skipped = True
                continue

            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)
            elif isinstance(effect, RevealCard):
                await self._apply_reveal(gs, player)
                result_effects.append({"type": "reveal", "target": effect.target})

        await self._add_log(
            gs, "soc",
            f"{player.name} spielt \"{card.get('title')}\"",
            ["SOC", "GM", "CYREM"],
        )
        await self.db.commit()
        return {"card": card, "effects": result_effects}

    async def _play_management(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a management card."""
        # Check for NegateNext defense against MANAGEMENT
        stats = dict(gs.stats or {})
        negate = stats.get("negate_next")
        if negate and negate in ("MANAGEMENT", None):
            stats.pop("negate_next", None)
            gs.stats = stats
            await self._add_log(
                gs, "system",
                f"Management-Karte \"{card.get('title')}\" wurde durch Negation aufgehoben!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "negated"}]}

        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"), card.get("effects"))
        result_effects = []

        for effect in effects_parsed:
            if isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                stats = dict(gs.stats or {})
                stats["skip_turn"] = effect.target
                gs.stats = stats
                result_effects.append({"type": "skip_turn", "target": effect.target})
            elif isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)
            elif isinstance(effect, RevealCard):
                await self._apply_reveal(gs, player)
                result_effects.append({"type": "reveal", "target": effect.target})
            elif isinstance(effect, ExtraPlay):
                stats = dict(gs.stats or {})
                stats["extra_play"] = str(player.id)
                gs.stats = stats
                result_effects.append({"type": "extra_play", "target": effect.target})
            elif isinstance(effect, DiscardCard):
                result_effects.append({"type": "discard", "target": effect.target, "card_type": effect.card_type})
                await self._apply_forced_discard(gs, effect)
            elif isinstance(effect, RemoveCard):
                removed = await self._apply_remove_card(gs, effect.card_type, effect.count)
                result_effects.append({"type": "remove_card", "card_type": effect.card_type, "removed": removed})

        # Counter window REMOVED for Management cards as per user request
        # await self._create_counter_window(gs, card, player)

        await self._add_log(
            gs,
            "apt" if player.role == "APT" or pgs.switched_to_apt else "soc",
            f"{player.name} spielt \"{card.get('title')}\"",
            ["SOC", "APT", "GM", "CYREM"],
        )
        await self.db.commit()
        return {"card": card, "effects": result_effects}

    async def _play_insider(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle insider card being played.

        If played by a SOC player: triggers betrayal — player switches to APT side, hand is discarded.
        If played by an APT player: applies card effects only (no side switch).
        """
        # Check for PreventCard defense against INSIDER
        stats = dict(gs.stats or {})
        prevent = stats.get("prevent_card_type")
        if prevent and prevent == "INSIDER":
            stats.pop("prevent_card_type", None)
            gs.stats = stats
            await self._add_log(
                gs, "system",
                f"Insider-Karte \"{card.get('title')}\" wurde durch aktive Verteidigung verhindert!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "prevented"}], "insider_triggered": False}

        # Check for NegateNext defense against INSIDER
        negate = stats.get("negate_next")
        if negate and negate in ("INSIDER", None):
            stats.pop("negate_next", None)
            gs.stats = stats
            await self._add_log(
                gs, "system",
                f"Insider-Karte \"{card.get('title')}\" wurde durch Negation aufgehoben!",
                ["SOC", "APT", "GM", "CYREM"],
            )
            return {"card": card, "effects": [{"type": "negated"}], "insider_triggered": False}

        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"), card.get("effects"))
        result_effects = []

        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                stats = dict(gs.stats or {})
                stats["skip_turn"] = effect.target
                gs.stats = stats
                result_effects.append({"type": "skip_turn", "target": effect.target})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)
            elif isinstance(effect, RevealCard):
                await self._apply_reveal(gs, player)
                result_effects.append({"type": "reveal", "target": effect.target})
            elif isinstance(effect, ExtraPlay):
                stats = dict(gs.stats or {})
                stats["extra_play"] = str(player.id)
                gs.stats = stats
                result_effects.append({"type": "extra_play", "target": effect.target})
            elif isinstance(effect, DiscardCard):
                result_effects.append({"type": "discard", "target": effect.target, "card_type": effect.card_type})
                await self._apply_forced_discard(gs, effect)
            elif isinstance(effect, DamageBonus):
                stats = dict(gs.stats or {})
                stats["damage_bonus"] = effect.amount
                gs.stats = stats
                result_effects.append({"type": "damage_bonus", "amount": effect.amount})

        is_soc = player.role == "SOC" and not pgs.switched_to_apt

        if is_soc:
            # SOC player betrayal: switch to APT side and discard hand
            pgs.insider_triggered = True
            pgs.switched_to_apt = True
            pgs.hand = []

            await self._add_log(
                gs, "system",
                f"INSIDER! {player.name} wechselt auf die APT-Seite!",
                ["SOC", "APT", "GM", "CYREM"],
            )
        else:
            # APT playing an insider card — apply effects only
            await self._add_log(
                gs, "apt",
                f"{player.name} spielt Insider-Karte \"{card.get('title')}\"",
                ["APT", "GM"],
            )

        # Counter window
        await self._create_counter_window(gs, card, player)

        await self.db.commit()
        return {"card": card, "effects": result_effects, "insider_triggered": is_soc}

    async def _play_tool(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a SOC tool card."""
        # Cost is already paid in Shop, no deduction here.

        # Add to active effects
        active_effects = list(pgs.active_effects or [])
        active_effects.append({
            "card_id": card.get("id"),
            "title": card.get("title"),
            "text": card.get("text", []),
        })
        pgs.active_effects = active_effects

        # Parse and apply immediate effects
        effects_parsed = parse_card_effects(card.get("text", []), effects_json=card.get("effects"))
        result_effects = []
        stats = dict(gs.stats or {})

        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, NegateNext):
                stats["negate_next"] = effect.card_type
                result_effects.append({"type": "negate_next", "card_type": effect.card_type})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)
            elif isinstance(effect, DamageReduction):
                if effect.ongoing:
                    stats["damage_reduction_ongoing"] = effect.amount
                elif effect.percent > 0:
                    stats["damage_reduction_pct"] = effect.percent
                else:
                    stats["damage_reduction"] = stats.get("damage_reduction", 0) + effect.amount
                result_effects.append({"type": "damage_reduction", "amount": effect.amount, "percent": effect.percent})
            elif isinstance(effect, DamageImmunity):
                stats["damage_immune"] = True
                result_effects.append({"type": "damage_immunity"})
            elif isinstance(effect, PreventCard):
                stats["prevent_card_type"] = effect.card_type
                result_effects.append({"type": "prevent_card", "card_type": effect.card_type})
            elif isinstance(effect, RevealCard):
                await self._apply_reveal(gs, player)
                result_effects.append({"type": "reveal", "target": effect.target})
            elif isinstance(effect, PeekDeck):
                peek_result = await self._apply_peek_deck(gs, effect.deck)
                result_effects.append({"type": "peek", "deck": effect.deck, "card": peek_result})
            elif isinstance(effect, RemoveCard):
                removed = await self._apply_remove_card(gs, effect.card_type, effect.count)
                result_effects.append({"type": "remove_card", "card_type": effect.card_type, "removed": removed})
            elif isinstance(effect, ExtraPlay):
                stats["extra_play"] = str(player.id)
                result_effects.append({"type": "extra_play", "target": effect.target})

        gs.stats = stats

        await self._add_log(
            gs, "soc",
            f"{player.name} setzt \"{card.get('title')}\" ein",
            ["SOC", "GM"],
        )
        await self.db.commit()
        return {"card": card, "effects": result_effects}

    async def advance_stage(
        self, game_state_id: uuid.UUID, player_id: uuid.UUID, target_stage: int | None = None
    ) -> dict:
        """APT advances to next target stage. Optional stages can be skipped."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        player = await self.db.get(Player, player_id)
        pgs = await self._get_player_state(gs.id, player_id)

        if player.role != "APT" and not pgs.switched_to_apt:
            raise ValueError("Nur APT kann Stages erhöhen")

        if not gs.apt_target_card_id:
            raise ValueError("Kein Ziel gewählt")

        target_card = await self.db.get(Card, gs.apt_target_card_id)
        stages = parse_stages_from_card(target_card.text or [])
        pts_per_stage = parse_points_per_stage(target_card.footer or "")

        max_stage = max((s["index"] for s in stages), default=0)

        # Check if already advanced this round
        stats = dict(gs.stats or {})
        if stats.get("stage_advanced_this_round"):
            raise ValueError("Nur eine Stage-Erhöhung pro Runde erlaubt.")

        if target_stage is not None:
            new_stage = target_stage
        else:
            # Default: advance by 1, but skip optional stages if the next one is optional
            new_stage = gs.apt_target_stage + 1

        if new_stage > max_stage:
            raise ValueError("Bereits auf maximaler Stage")
        if new_stage <= gs.apt_target_stage:
            raise ValueError("Kann nicht zurückgehen")

        # Validate: can only skip stages that are optional
        for idx in range(gs.apt_target_stage + 1, new_stage):
            stage_info = next((s for s in stages if s["index"] == idx), None)
            if stage_info and not stage_info.get("optional", False):
                raise ValueError(f"Stage {idx} ist nicht optional und kann nicht übersprungen werden")

        gs.apt_target_stage = new_stage
        
        # Mark as advanced
        stats["stage_advanced_this_round"] = True
        gs.stats = stats

        stage_name = next((s["name"] for s in stages if s["index"] == new_stage), f"Stage {new_stage}")
        
        await self._add_log(
            gs, "system",
            f"APT erreicht {stage_name}! (+{pts_per_stage} Punkte)",
            ["SOC", "APT", "GM", "CYREM"],
        )

        stage_points = pts_per_stage
        pgs.points += stage_points

        stage_info = next((s for s in stages if s["index"] == new_stage), {})
        if stage_info.get("description"):
             await self._add_log(gs, "system", f"Stage-Effekt: {stage_info['description']}", ["SOC", "APT", "GM", "CYREM"])

        # Check win
        player_states = await self._get_all_player_states(gs.id)
        decks = await self._get_deck_counts(gs.id)
        win = check_win(gs, player_states, target_card, "APT", decks=decks)
        result = {"new_stage": new_stage, "stage_name": stage_name, "points_earned": stage_points}
        if win:
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            result["game_over"] = {"winner": win[0], "reason": win[1]}

        await self.db.commit()
        return result

    async def attempt_counter(
        self, game_state_id: uuid.UUID, player_id: uuid.UUID, card_instance_id: str
    ) -> dict:
        """Attempt to counter a pending action."""
        gs = await self.db.get(GameState, game_state_id)
        pgs = await self._get_player_state(gs.id, player_id)
        player = await self.db.get(Player, player_id)

        # Find unresolved counter window
        result = await self.db.execute(
            select(PendingAction).where(
                PendingAction.game_state_id == gs.id,
                PendingAction.action_type == "counter_window",
                PendingAction.resolved == False,
            ).order_by(PendingAction.id.desc()).limit(1)
        )
        pa = result.scalar_one_or_none()
        if not pa:
            raise ValueError("Keine aktive Konter-Möglichkeit")

        counter_name = pa.data.get("counter_name", "")

        # Find the counter card in player's hand
        card_in_hand = None
        card_index = -1
        for i, c in enumerate(pgs.hand):
            if c.get("instance_id") == card_instance_id:
                card_in_hand = c
                card_index = i
                break

        if not card_in_hand:
            raise ValueError("Karte nicht in der Hand")

        # Verify this card matches the counter
        if not can_counter([card_in_hand], counter_name):
            raise ValueError(f"Diese Karte ist kein gültiger Konter für '{counter_name}'")

        # Remove counter card from hand
        new_hand = list(pgs.hand)
        new_hand.pop(card_index)
        pgs.hand = new_hand

        # Mark pending action as resolved
        pa.resolved = True

        # Revert the effect (add back points that were lost)
        original_card = pa.data.get("card", {})
        original_cost = abs(original_card.get("cost", 0))
        if original_cost > 0:
            soc_states = await self._get_soc_player_states(gs.id)
            for soc_pgs in soc_states:
                soc_pgs.points += original_cost

        # Update stats
        stats = dict(gs.stats or {})
        stats["counters_used"] = stats.get("counters_used", 0) + 1
        gs.stats = stats

        await self._add_log(
            gs, "soc",
            f"{player.name} kontert mit \"{card_in_hand.get('title')}\"! Effekt negiert.",
            ["SOC", "APT", "GM", "CYREM"],
        )

        await self.db.commit()
        return {"countered": True, "counter_card": card_in_hand}

    async def decline_counter(self, game_state_id: uuid.UUID) -> dict:
        """Decline the counter opportunity."""
        gs = await self.db.get(GameState, game_state_id)

        result = await self.db.execute(
            select(PendingAction).where(
                PendingAction.game_state_id == gs.id,
                PendingAction.action_type == "counter_window",
                PendingAction.resolved == False,
            ).order_by(PendingAction.id.desc()).limit(1)
        )
        pa = result.scalar_one_or_none()
        if pa:
            pa.resolved = True
            # Trigger deferred effects
            await self._resolve_deferred_pa_effects(gs, pa)

        await self.db.commit()
        return {"declined": True}

    async def resolve_dice(self, game_state_id: uuid.UUID, roll: Optional[int] = None, player_id: Optional[uuid.UUID] = None) -> dict:
        """Resolve a pending dice roll."""
        gs = await self.db.get(GameState, game_state_id)

        result = await self.db.execute(
            select(PendingAction).where(
                PendingAction.game_state_id == gs.id,
                PendingAction.action_type == "dice_roll",
                PendingAction.resolved == False,
            ).order_by(PendingAction.id.desc()).limit(1)
        )
        pa = result.scalar_one_or_none()
        if not pa:
            raise ValueError("Kein ausstehender Würfelwurf")

        # Verify turn-blocking: only 'played_by' can roll
        if player_id and pa.data.get("played_by") and str(player_id) != pa.data["played_by"]:
             raise ValueError("Nur der aktive Spieler kann würfeln")

        if roll is None:
            roll = roll_d6()

        card = pa.data.get("card", {})
        base_cost = pa.data.get("base_cost", 0)
        dice_effect = card.get("dice_effect", {})

        dice_result = resolve_event_dice(dice_effect, roll)
        pa.resolved = True

        # Apply card effects (Base effects separate from dice roll)
        if pa.data.get("is_event_phase"):
            # If drawn during Event Phase, we parse effects from text (matching _apply_event_phase_card behavior)
            # This ensures "SOC loses X points" and other text effects are applied.
            effects_parsed = parse_card_effects(
                card.get("text", []), card.get("cost"), card.get("effects")
            )
            for effect in effects_parsed:
                if isinstance(effect, PointChange):
                    if effect.target == "SOC":
                        for soc_pgs in await self._get_soc_player_states(gs.id):
                            soc_pgs.points = max(0, soc_pgs.points + effect.amount)
                            # Log effect if it's significant (avoid double logging if dice also logs)
                            # But distinguishing is hard, so we log.
                            await self._add_log(gs, "soc", f"SOC {'erhält' if effect.amount >= 0 else 'verliert'} {abs(effect.amount)} Punkte (Basis-Ereignis)", ["SOC", "APT", "GM"])
                    elif effect.target == "APT":
                        for apt_pgs in await self._get_apt_player_states(gs.id):
                            apt_pgs.points = max(0, apt_pgs.points + effect.amount)
                            await self._add_log(gs, "apt", f"APT {'erhält' if effect.amount >= 0 else 'verliert'} {abs(effect.amount)} Punkte (Basis-Ereignis)", ["SOC", "APT", "GM"])
                    elif effect.target == "ACTIVE":
                         # Apply to the player who triggered the roll (usually stored in pa.data.played_by)
                         target_id = pa.data.get("played_by")
                         if target_id:
                             target_pgs = await self._get_player_state(gs.id, uuid.UUID(target_id))
                             if target_pgs:
                                 target_pgs.points = max(0, target_pgs.points + effect.amount)
                                 role = target_pgs.player.role if target_pgs.player else "ACTIVE"
                                 await self._add_log(gs, role.lower(), f"{role} {'erhält' if effect.amount >= 0 else 'verliert'} {abs(effect.amount)} Punkte (Basis-Ereignis)", ["SOC", "APT", "GM"])
                elif isinstance(effect, DrawCard):
                    # Give drawn card to the roller (or random if not set?)
                    # _apply_event_phase_card uses random eligible.
                    # Here we have 'played_by' if set (roller), or we pick random.
                    target_id = pa.data.get("played_by")
                    target_pgs = None
                    if target_id:
                        target_pgs = await self._get_player_state(gs.id, uuid.UUID(target_id))
                    
                    if not target_pgs:
                         all_states = await self._get_all_player_states(gs.id)
                         eligible = [p for p in all_states if p.player and p.player.role in ("SOC", "APT")]
                         if eligible:
                             target_pgs = random.choice(eligible)
                    
                    if target_pgs:
                        await self._apply_draw_card(gs, target_pgs, effect.count, effect.from_category)
                # Add other effects as needed (e.g. SkipTurn) if they appear on dice events
                elif isinstance(effect, SkipTurn):
                    stats = dict(gs.stats or {})
                    stats["skip_turn"] = effect.target
                    gs.stats = stats
        else:
            # If played manually (e.g. by APT), _play_event passed a calculated 'base_cost'
            # encompassing the intended effect (usually damage).
            base_cost = pa.data.get("base_cost", 0)
            played_by_id = pa.data.get("played_by")
            soc_states = await self._get_soc_player_states(gs.id)
            if base_cost > 0:
                for soc_pgs in soc_states:
                    soc_pgs.points -= base_cost
            elif base_cost < 0:
                # Negative cost = gain
                for soc_pgs in soc_states:
                    soc_pgs.points += abs(base_cost)

        # Apply dice bonus/penalty
        if dice_result["target"] == "SOC" and dice_result["points"] != 0:
            for soc_pgs in await self._get_soc_player_states(gs.id):
                soc_pgs.points += dice_result["points"]
        elif dice_result["target"] == "APT" and dice_result["points"] != 0:
            apt_states = await self._get_apt_player_states(gs.id)
            for apt_pgs in apt_states:
                apt_pgs.points += dice_result["points"]
        elif dice_result["target"] == "ACTIVE" and dice_result["points"] != 0:
            # Bonus goes to the active player (who played the event or rolled)
            played_by_id = pa.data.get("played_by")
            if played_by_id:
                pgs = await self._get_player_state(gs.id, uuid.UUID(played_by_id))
                pgs.points += dice_result["points"]

        await self._add_log(
            gs, "system",
            f"Würfelergebnis: {roll} – {dice_result['effect_text']}",
            ["SOC", "APT", "GM", "CYREM"],
        )

        # Check win after points change
        all_player_states = await self._get_all_player_states(gs.id)
        target_card = await self.db.get(Card, gs.apt_target_card_id) if gs.apt_target_card_id else None
        decks = await self._get_deck_counts(gs.id)
        win = check_win(gs, all_player_states, target_card, decks=decks)
        
        # Hide the event card after resolution if it was an event phase roll
        if pa.data.get("is_event_phase"):
            stats = dict(gs.stats or {})
            if "current_event_card" in stats:
                del stats["current_event_card"]
                gs.stats = stats

        if win:
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            dice_result["game_over"] = {"winner": win[0], "reason": win[1]}

        await self.db.commit()
        return dice_result

    async def discard_cards(
        self, game_state_id: uuid.UUID, player_id: uuid.UUID, card_instance_ids: list[str]
    ) -> dict:
        """Discard cards from hand (during cleanup)."""
        gs = await self.db.get(GameState, game_state_id)
        pgs = await self._get_player_state(gs.id, player_id)

        new_hand = [c for c in pgs.hand if c.get("instance_id") not in card_instance_ids]
        discarded = len(pgs.hand) - len(new_hand)
        pgs.hand = new_hand

        if len(pgs.hand) > self.settings.HAND_LIMIT:
            raise ValueError(
                f"Noch {len(pgs.hand)} Karten – Limit ist {self.settings.HAND_LIMIT}"
            )

        player = await self.db.get(Player, player_id)
        await self._add_log(
            gs, "system",
            f"{player.name} wirft {discarded} Karten ab",
            ["GM"],
        )

        await self.db.commit()
        return {"hand_size": len(pgs.hand), "discarded": discarded}

    # ── Helpers ───────────────────────────────────────────────

    async def _apply_peek_deck(self, gs: GameState, deck_name: str) -> Optional[dict]:
        """Peek at the top card of a deck without drawing it."""
        try:
            deck = await self._get_deck(gs.id, deck_name)
            if deck.card_ids:
                card = await self.db.get(Card, deck.card_ids[0])
                if card:
                    return self._card_to_hand_item(card)
        except ValueError:
            pass
        return None

    async def _apply_remove_card(self, gs: GameState, card_type: str, count: int) -> int:
        """Permanently remove cards of a given type from their deck."""
        try:
            deck = await self._get_deck(gs.id, card_type)
            removed = 0
            remaining = list(deck.card_ids)
            for _ in range(min(count, len(remaining))):
                if remaining:
                    remaining.pop(random.randrange(len(remaining)))
                    removed += 1
            deck.card_ids = remaining
            if removed:
                await self._add_log(
                    gs, "system",
                    f"{removed} Karte(n) aus dem {card_type}-Stapel dauerhaft entfernt",
                    ["SOC", "APT", "GM", "CYREM"],
                )
            return removed
        except ValueError:
            return 0

    async def _apply_forced_discard(self, gs: GameState, effect: 'DiscardCard'):
        """Force a target side to discard cards of a specific type."""
        if effect.target == "SOC":
            target_states = await self._get_soc_player_states(gs.id)
        else:
            target_states = await self._get_apt_player_states(gs.id)

        for target_pgs in target_states:
            discarded = 0
            new_hand = []
            for c in (target_pgs.hand or []):
                if discarded < effect.count and (not effect.card_type or c.get("category") == effect.card_type):
                    discarded += 1
                    continue
                new_hand.append(c)
            if discarded > 0:
                target_pgs.hand = new_hand
                player = await self.db.get(Player, target_pgs.player_id)
                name = player.name if player else "?"
                await self._add_log(
                    gs, "system",
                    f"{name} muss {discarded} {effect.card_type or ''}-Karte(n) abwerfen",
                    ["SOC", "APT", "GM", "CYREM"],
                )

    async def _apply_reveal(self, gs: GameState, player: Player):
        """Reveal the opponent's last played card in the game log."""
        # If SOC plays reveal, show APT's last card; vice versa
        is_soc = player.role == "SOC"
        if is_soc:
            opponent_states = await self._get_apt_player_states(gs.id)
        else:
            opponent_states = await self._get_soc_player_states(gs.id)

        for opp_pgs in opponent_states:
            played = opp_pgs.played_cards or []
            if played:
                last_card = played[-1]
                await self._add_log(
                    gs, "system",
                    f"Aufgedeckt: {last_card.get('title', '?')} ({last_card.get('category', '?')})",
                    ["SOC", "APT", "GM", "CYREM"],
                )
                return
            # Also reveal hand size
            hand_size = len(opp_pgs.hand or [])
            opp_player = await self.db.get(Player, opp_pgs.player_id)
            opp_name = opp_player.name if opp_player else "Gegner"
            await self._add_log(
                gs, "system",
                f"{opp_name} hat {hand_size} Karte(n) auf der Hand.",
                ["SOC", "GM"] if is_soc else ["APT", "GM"],
            )

    async def _create_counter_window(self, gs: GameState, card: dict, player: Player, target_stage: int | None = None):
        """Create a counter window PendingAction with expiry, or advance stage immediately if no counter."""
        counter_name = parse_counter_from_footer(card.get("footer", ""))
        
        if counter_name:
            timeout_seconds = self.settings.COUNTER_WINDOW_MS / 1000
            pa_data = {
                "card": card,
                "counter_name": counter_name,
                "played_by": str(player.id),
            }
            if target_stage is not None:
                pa_data["target_stage"] = target_stage

            pa = PendingAction(
                game_state_id=gs.id,
                action_type="counter_window",
                data=pa_data,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=timeout_seconds),
            )
            self.db.add(pa)
            
        elif target_stage is not None:
             # No counter possible, but stage advancement is needed immediately
             await self.advance_stage(gs.id, player.id, target_stage=target_stage)
             await self._add_log(
                gs, "system",
                f"Stage-Aufstieg abgeschlossen! (durch {card.get('tool_class', 'Tool')}-Karte)",
                ["SOC", "APT", "GM", "CYREM"]
            )

    async def resolve_expired_counters(self, game_state_id: uuid.UUID) -> list[dict]:
        """Auto-resolve any expired counter windows. Returns list of resolved actions."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            return []
        result = await self.db.execute(
            select(PendingAction).where(
                PendingAction.game_state_id == game_state_id,
                PendingAction.action_type == "counter_window",
                PendingAction.resolved == False,
                PendingAction.expires_at <= datetime.now(timezone.utc),
            )
        )
        resolved = []
        for pa in result.scalars().all():
            pa.resolved = True
            await self._resolve_deferred_pa_effects(gs, pa)
            resolved.append({"action_id": str(pa.id), "card": pa.data.get("card", {})})
        if resolved:
            await self.db.flush()
        return resolved

    async def _resolve_deferred_pa_effects(self, gs: GameState, pa: PendingAction):
        """Apply effects that were deferred until counter window resolution."""
        target_stage = pa.data.get("target_stage")
        played_by = pa.data.get("played_by")
        if target_stage is not None and played_by:
            try:
                # Trigger stage advancement if it was successful
                await self.advance_stage(gs.id, uuid.UUID(played_by), target_stage=target_stage)
                await self._add_log(
                    gs, "system",
                    f"Stage-Aufstieg abgeschlossen! (durch {pa.data.get('card', {}).get('tool_class')}-Karte)",
                    ["SOC", "APT", "GM", "CYREM"]
                )
            except ValueError:
                pass

    async def _resolve_action_subphase_d(self, gs: GameState, all_pgs: list[PlayerGameState] | None = None):
        """Calculate Phase 3 result and return to sub-phase b (next attack)."""
        stats = dict(gs.stats or {})
        last_pa_id = stats.get("last_attack_pa")

        if last_pa_id:
            # Resolve any pending counter window as 'ignored/declined' if not already resolved
            pa = await self.db.get(PendingAction, uuid.UUID(last_pa_id))
            if pa and not pa.resolved:
                pa.resolved = True
                # Success for APT!
                await self._resolve_deferred_pa_effects(gs, pa)

        # Log resolution
        await self._add_log(gs, "system", "Angriff-Sequenz abgeschlossen.", ["SOC", "APT", "GM", "CYREM"])

        # Reset for next loop
        stats["sub_phase"] = "b"
        stats["last_attack_pa"] = None
        gs.stats = stats
        # Reset phase_ready for all players on c→b transition
        if all_pgs is None:
            all_pgs = await self._get_all_player_states(gs.id)
        for p in all_pgs:
            p.phase_ready = False

    async def _recycle_played_cards(self, gs: GameState, deck: Deck, category: str):
        """Shuffle played cards of a category back into an empty deck."""
        all_states = await self._get_all_player_states(gs.id)
        recycled = []
        for pgs in all_states:
            remaining = []
            for card in (pgs.played_cards or []):
                if card.get("category") == category and card.get("id"):
                    recycled.append(card["id"])
                else:
                    remaining.append(card)
            pgs.played_cards = remaining

        if recycled:
            random.shuffle(recycled)
            deck.card_ids = recycled
            await self._add_log(
                gs, "system",
                f"Stapel {category} wurde neu gemischt ({len(recycled)} Karten)",
                ["SOC", "APT", "GM", "CYREM"],
            )
            await self.db.flush()

    async def _apply_insider_penalties(self, gs: GameState, player_states: list[PlayerGameState]):
        """Deduct insider card cost from SOC players who never triggered their insider."""
        for pgs in player_states:
            if pgs.insider_card_id and not pgs.insider_triggered:
                insider_card = await self.db.get(Card, pgs.insider_card_id)
                if insider_card:
                    penalty = abs(insider_card.cost or 0)
                    if penalty > 0:
                        pgs.points -= penalty
                        player = await self.db.get(Player, pgs.player_id)
                        name = player.name if player else "Unknown"
                        await self._add_log(
                            gs, "system",
                            f"{name}: Insider-Karte nicht gespielt – {penalty} Punkte Abzug",
                            ["SOC", "APT", "GM", "CYREM"],
                        )
        await self.db.flush()

    async def _apply_point_change(self, gs: GameState, triggering_pgs: PlayerGameState, effect: PointChange):
        if effect.target == "SOC":
            soc_states = await self._get_soc_player_states(gs.id)
            for soc_pgs in soc_states:
                soc_pgs.points += effect.amount
        elif effect.target == "APT":
            apt_states = await self._get_apt_player_states(gs.id)
            for apt_pgs in apt_states:
                apt_pgs.points += effect.amount
        elif effect.target == "ACTIVE":
            triggering_pgs.points += effect.amount
        elif effect.target == "OPPONENT":
            player = await self.db.get(Player, triggering_pgs.player_id)
            if player.role == "SOC" and not triggering_pgs.switched_to_apt:
                apt_states = await self._get_apt_player_states(gs.id)
                for apt_pgs in apt_states:
                    apt_pgs.points += effect.amount
            else:
                soc_states = await self._get_soc_player_states(gs.id)
                for soc_pgs in soc_states:
                    soc_pgs.points += effect.amount

    async def _get_deck_counts(self, game_state_id: uuid.UUID) -> dict[str, int]:
        """Get remaining card counts for all decks."""
        result = await self.db.execute(
            select(Deck).where(Deck.game_state_id == game_state_id)
        )
        return {d.category: len(d.card_ids) for d in result.scalars().all()}

    async def _get_deck(self, game_state_id: uuid.UUID, category: str) -> Deck:
        result = await self.db.execute(
            select(Deck).where(
                Deck.game_state_id == game_state_id,
                Deck.category == category,
            )
        )
        deck = result.scalar_one_or_none()
        if not deck:
            raise ValueError(f"Deck {category} nicht gefunden")
        return deck

    @staticmethod
    def _draw_from_deck(deck: Deck) -> str:
        """Draw the top card from a deck, reassigning the list so SQLAlchemy detects the change."""
        remaining = list(deck.card_ids)
        card_id = remaining.pop(0)
        deck.card_ids = remaining
        return card_id

    async def _get_player_state(self, game_state_id: uuid.UUID, player_id: uuid.UUID) -> PlayerGameState:
        result = await self.db.execute(
            select(PlayerGameState).where(
                PlayerGameState.game_state_id == game_state_id,
                PlayerGameState.player_id == player_id,
            )
        )
        pgs = result.scalar_one_or_none()
        if not pgs:
            raise ValueError("Player game state not found")
        return pgs

    async def _get_all_player_states(self, game_state_id: uuid.UUID) -> list[PlayerGameState]:
        result = await self.db.execute(
            select(PlayerGameState)
            .where(PlayerGameState.game_state_id == game_state_id)
            .options(selectinload(PlayerGameState.player))
        )
        return list(result.scalars().all())

    async def _get_soc_player_states(self, game_state_id: uuid.UUID) -> list[PlayerGameState]:
        all_states = await self._get_all_player_states(game_state_id)
        return [ps for ps in all_states if ps.player and ps.player.role == "SOC" and not ps.switched_to_apt]

    async def _get_apt_player_states(self, game_state_id: uuid.UUID) -> list[PlayerGameState]:
        all_states = await self._get_all_player_states(game_state_id)
        return [ps for ps in all_states if ps.player and (ps.player.role == "APT" or ps.switched_to_apt)]

    async def _get_apt_player(self, gs: GameState) -> Optional[Player]:
        result = await self.db.execute(
            select(Player).where(Player.room_id == gs.room_id, Player.role == "APT")
        )
        return result.scalar_one_or_none()

    async def _add_log(self, gs: GameState, entry_type: str, message: str, visible_to: list[str]):
        log = GameLog(
            game_state_id=gs.id,
            entry_type=entry_type,
            message=message,
            visible_to=visible_to,
        )
        self.db.add(log)

    @staticmethod
    def _check_synergy_complete(chain: list[str]) -> bool:
        """Check if the synergy chain contains a complete RECON→LATERAL→IMPACT sequence."""
        # Look for the sequence in order (not necessarily consecutive)
        target = ["RECON", "LATERAL", "IMPACT"]
        idx = 0
        for tc in chain:
            if idx < len(target) and tc == target[idx]:
                idx += 1
        return idx == len(target)

    @staticmethod
    def _card_to_hand_item(card: Card | dict) -> dict:
        """Convert a Card ORM object or dict to a hand item dict with unique instance_id."""
        if isinstance(card, dict):
            return {
                "instance_id": str(uuid.uuid4()),
                **card,
            }
        return {
            "instance_id": str(uuid.uuid4()),
            "id": card.id,
            "category": card.category,
            "title": card.title,
            "icon": card.icon,
            "cost": card.cost,
            "text": card.text,
            "footer": card.footer,
            "card_type": card.card_type,
            "is_free_card": card.is_free_card,
            "tool_class": card.tool_class,
            "requires_target_stage": card.requires_target_stage,
            "synergy_with": card.synergy_with,
            "dice_effect": card.dice_effect,
            "slug": card.slug,
            "effects": card.effects,
        }
