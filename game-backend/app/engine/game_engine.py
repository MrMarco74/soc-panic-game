import re
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.engine.counter_system import can_counter, find_counter_card, parse_counter_from_footer
from app.engine.dice import resolve_event_dice, roll_d6
from app.engine.effect_parser import CostMultiplier, DrawCard, NegateNext, PointChange, SkipTurn, parse_card_effects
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
        result = await self.db.execute(
            select(Room).where(Room.id == room_id).options(selectinload(Room.players))
        )
        room = result.scalar_one_or_none()
        if not room:
            raise ValueError("Room not found")

        # Create game state
        gs = GameState(
            room_id=room_id,
            round_number=1,
            phase="SETUP",
            max_rounds=self.settings.MAX_ROUNDS,
            stats={"cards_played_soc": 0, "cards_played_apt": 0, "counters_used": 0},
        )
        self.db.add(gs)
        await self.db.flush()

        # Create decks from card DB
        await self._create_decks(gs)

        # Create player game states
        for player in room.players:
            starting_points = (
                self.settings.APT_STARTING_POINTS
                if player.role == "APT"
                else self.settings.SOC_STARTING_POINTS
            )
            # GM and CYREM are observers, still create state with 0 points
            if player.role in ("GM", "CYREM"):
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
        await self._deal_initial_cards(gs, room.players)

        await self._add_log(gs, "system", "Spiel gestartet", ["SOC", "APT", "GM", "CYREM"])
        await self.db.commit()
        return gs

    async def _create_decks(self, gs: GameState):
        """Create shuffled decks for each card category."""
        categories = ["APT_TARGETS", "APT_TOOLS", "EVENT", "MANAGEMENT", "DEFENSE", "INSIDER", "TOOL"]
        for cat in categories:
            result = await self.db.execute(select(Card.id).where(Card.category == cat))
            card_ids = [row[0] for row in result.fetchall()]
            random.shuffle(card_ids)
            deck = Deck(game_state_id=gs.id, category=cat, card_ids=card_ids)
            self.db.add(deck)
        await self.db.flush()

    async def _deal_initial_cards(self, gs: GameState, players: list[Player]):
        """Deal starting hands according to rules."""
        apt_player = next((p for p in players if p.role == "APT"), None)
        soc_players = [p for p in players if p.role == "SOC"]

        if apt_player:
            # APT draws 2 target choices
            target_deck = await self._get_deck(gs.id, "APT_TARGETS")
            target_choices = []
            for _ in range(min(2, len(target_deck.card_ids))):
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

            # APT draws initial hand
            apt_pgs = await self._get_player_state(gs.id, apt_player.id)
            apt_tool_deck = await self._get_deck(gs.id, "APT_TOOLS")
            for _ in range(min(self.settings.APT_INITIAL_HAND, len(apt_tool_deck.card_ids))):
                card_id = self._draw_from_deck(apt_tool_deck)
                card = await self.db.get(Card, card_id)
                if card:
                    apt_pgs.hand = [*apt_pgs.hand, self._card_to_hand_item(card)]

            await self._add_log(gs, "apt", f"APT zieht {self.settings.APT_INITIAL_HAND} Startkarten", ["APT", "GM"])

        # SOC Lead (first SOC player) draws tools
        if soc_players:
            soc_lead = soc_players[0]
            soc_lead_pgs = await self._get_player_state(gs.id, soc_lead.id)
            tool_deck = await self._get_deck(gs.id, "TOOL")
            for _ in range(min(self.settings.SOC_LEAD_TOOLS, len(tool_deck.card_ids))):
                card_id = self._draw_from_deck(tool_deck)
                card = await self.db.get(Card, card_id)
                if card:
                    soc_lead_pgs.hand = [*soc_lead_pgs.hand, self._card_to_hand_item(card)]

            await self._add_log(
                gs, "soc", f"SOC-Lead zieht {self.settings.SOC_LEAD_TOOLS} Tool-Karten", ["SOC", "GM"]
            )

        # Each SOC player draws 1 insider card
        insider_deck = await self._get_deck(gs.id, "INSIDER")
        for soc_p in soc_players:
            if not insider_deck.card_ids:
                break
            card_id = self._draw_from_deck(insider_deck)
            pgs = await self._get_player_state(gs.id, soc_p.id)
            pgs.insider_card_id = card_id
            await self._add_log(
                gs, "system", f"{soc_p.name} erhält eine Insider-Karte", ["GM"]
            )

        await self.db.flush()

    async def apt_choose_target(self, game_state_id: uuid.UUID, player_id: uuid.UUID, target_card_id: str):
        """APT selects one of the two drawn targets."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        choices = gs.apt_target_choices or []
        chosen = next((c for c in choices if c["id"] == target_card_id), None)
        if not chosen:
            raise ValueError("Invalid target choice")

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

        phase_order = ["BUDGET", "SHOP", "ACTION", "CLEANUP"]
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
        elif gs.phase == "SHOP":
            await self._add_log(gs, "system", "Shop-Phase gestartet", ["SOC", "APT", "GM", "CYREM"])
        elif gs.phase == "ACTION":
            await self._add_log(gs, "system", "Action-Phase gestartet", ["SOC", "APT", "GM", "CYREM"])
        elif gs.phase == "CLEANUP":
            await self._start_cleanup_phase(gs)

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
        # Check win conditions
        player_states = await self._get_all_player_states(gs.id)
        target_card = await self.db.get(Card, gs.apt_target_card_id) if gs.apt_target_card_id else None
        win = check_win(gs, player_states, target_card)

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
            win = check_win(gs, player_states, target_card)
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
        if gs.phase != "SHOP":
            raise ValueError("Can only buy in SHOP phase")

        player = await self.db.get(Player, player_id)
        if not player:
            raise ValueError("Player not found")

        pgs = await self._get_player_state(gs.id, player_id)

        # Validate role can buy this category
        self._validate_shop_access(player.role, pgs.switched_to_apt, category)

        # Enforce Hand Limit (Anti-Hoarding)
        if len(pgs.hand) >= self.settings.HAND_LIMIT:
            raise ValueError(f"Hand voll! Du hast bereits {len(pgs.hand)} Karten (Max: {self.settings.HAND_LIMIT}). Spiele oder wirf Karten ab.")

        # Calculate cost
        base_cost = self.settings.SHOP_COSTS.get(category, 0)
        actual_cost = int(base_cost * gs.cost_multiplier)

        if pgs.points < actual_cost:
            raise ValueError(f"Nicht genug Punkte ({pgs.points} < {actual_cost})")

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
            f"{player.name} kauft 1x {category} (Kosten: {actual_cost})",
            ["SOC", "APT", "GM", "CYREM"] if player.role == "GM" else
            (["SOC", "GM"] if player.role == "SOC" else ["APT", "GM"]),
        )

        # Check if points hit zero
        if pgs.points <= 0:
            await self._add_log(gs, "system", f"{player.name} hat 0 Punkte – Zug beendet", ["SOC", "APT", "GM", "CYREM"])

        await self.db.commit()
        return self._card_to_hand_item(card)

    def _validate_shop_access(self, role: str, switched_to_apt: bool, category: str):
        """Validate that a player role can buy from the given category."""
        effective_role = "APT" if switched_to_apt else role

        soc_categories = {"DEFENSE", "TOOL", "EVENT", "MANAGEMENT"}
        apt_categories = {"APT_TOOLS", "EVENT", "INSIDER", "MANAGEMENT"}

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
        cost = card_in_hand.get("cost", 0)
        
        # Enforce Free Card Limit (Max 2 per round per side)
        is_apt_side = player.role == "APT" or pgs.switched_to_apt
        side_key = "free_cards_played_apt" if is_apt_side else "free_cards_played_soc"
        
        if cost == 0:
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
            result = await self._play_apt_tool(gs, pgs, player, card_in_hand)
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
        win = check_win(gs, player_states, target_card, active_role)
        if win:
            gs.phase = "GAME_OVER"
            gs.winner = win[0]
            gs.win_reason = win[1]
            result["game_over"] = {"winner": win[0], "reason": win[1]}

        await self.db.commit()
        return result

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

        cost = abs(card.get("cost", 0))

        # Apply damage to SOC players
        soc_states = await self._get_soc_player_states(gs.id)
        if soc_states:
            damage_per_player = cost
            for soc_pgs in soc_states:
                soc_pgs.points -= damage_per_player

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

        # Create counter window
        await self._create_counter_window(gs, card, player)

        await self._add_log(
            gs, "apt",
            f"APT spielt \"{card.get('title')}\" – SOC verliert {cost} Punkte",
            ["SOC", "APT", "GM", "CYREM"],
        )
        effects = [{"type": "soc_damage", "amount": cost}]
        if synergy_bonus:
            effects.append({"type": "synergy_bonus", "amount": synergy_bonus})
            
        # Automatic Stage Progression
        # RECON moves 0 -> 1
        # LATERAL moves 1 -> 2
        # IMPACT moves 2 -> 3+
        if tool_class:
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

            if target_stage:
                try:
                    await self.advance_stage(gs.id, player.id, target_stage=target_stage)
                    await self._add_log(
                        gs, "system", 
                        f"Stage-Aufstieg automatisch ausgelöst durch {tool_class}-Karte!", 
                        ["SOC", "APT", "GM", "CYREM"]
                    )
                    effects.append({"type": "auto_stage_advance", "stage": target_stage})
                except ValueError:
                    # Ignore if advancement fails (e.g. stage restrictions)
                    pass

        return {"card": card, "effects": effects}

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
        cost = card.get("cost", 0)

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
            return {"card": card, "effects": [{"type": "dice_needed"}], "pending_dice": True}

        await self._add_log(
            gs, "apt" if player.role == "APT" else "soc",
            f"{player.name} spielt \"{card.get('title')}\"",
            ["SOC", "APT", "GM", "CYREM"],
        )
        return {"card": card, "effects": [{"type": "point_change", "amount": cost}]}

    async def _play_defense(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a defense card — SOC gains points."""
        gain = abs(card.get("cost", 0))
        pgs.points += gain

        await self._add_log(
            gs, "soc",
            f"{player.name} spielt \"{card.get('title')}\" – SOC gewinnt {gain} Punkte",
            ["SOC", "GM", "CYREM"],
        )
        return {"card": card, "effects": [{"type": "soc_gain", "amount": gain}]}

    async def _play_management(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a management card."""
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"))
        result_effects = []

        for effect in effects_parsed:
            if isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                result_effects.append({"type": "skip_turn", "target": effect.target})
            elif isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})

        # Counter window
        await self._create_counter_window(gs, card, player)

        await self._add_log(
            gs,
            "apt" if player.role == "APT" or pgs.switched_to_apt else "soc",
            f"{player.name} spielt \"{card.get('title')}\"",
            ["SOC", "APT", "GM", "CYREM"],
        )
        return {"card": card, "effects": result_effects}

    async def _play_insider(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle insider card being played.

        If played by a SOC player: triggers betrayal — player switches to APT side, hand is discarded.
        If played by an APT player: applies card effects only (no side switch).
        """
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"))
        result_effects = []

        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, CostMultiplier):
                gs.cost_multiplier = max(0.1, gs.cost_multiplier * effect.factor)
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                result_effects.append({"type": "skip_turn", "target": effect.target})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)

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
        effects_parsed = parse_card_effects(card.get("text", []))
        result_effects = []
        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, NegateNext):
                result_effects.append({"type": "negate_next", "card_type": effect.card_type})
            elif isinstance(effect, DrawCard):
                draw_result = await self._apply_draw_card(gs, pgs, effect.count, effect.from_category)
                result_effects.extend(draw_result)

        await self._add_log(
            gs, "soc",
            f"{player.name} setzt \"{card.get('title')}\" ein",
            ["SOC", "GM"],
        )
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
            # allow 0 -> 1 even if current is 0
            if new_stage == gs.apt_target_stage and new_stage == 0:
                 pass 
            else:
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

        stage_points = pts_per_stage * new_stage
        pgs.points += stage_points

        stage_info = next((s for s in stages if s["index"] == new_stage), {})
        if stage_info.get("description"):
             await self._add_log(gs, "system", f"Stage-Effekt: {stage_info['description']}", ["SOC", "APT", "GM", "CYREM"])

        # Check win
        player_states = await self._get_all_player_states(gs.id)
        win = check_win(gs, player_states, target_card, "APT")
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

        await self.db.commit()
        return {"declined": True}

    async def resolve_dice(self, game_state_id: uuid.UUID, roll: Optional[int] = None) -> dict:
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

        if roll is None:
            roll = roll_d6()

        card = pa.data.get("card", {})
        base_cost = pa.data.get("base_cost", 0)
        dice_effect = card.get("dice_effect", {})

        dice_result = resolve_event_dice(dice_effect, roll)
        pa.resolved = True

        # Apply base cost (event cost)
        played_by_id = pa.data.get("played_by")
        soc_states = await self._get_soc_player_states(gs.id)
        if base_cost > 0:
            for soc_pgs in soc_states:
                soc_pgs.points -= base_cost

        # Apply dice bonus/penalty
        if dice_result["target"] == "SOC" and dice_result["points"] != 0:
            for soc_pgs in soc_states:
                soc_pgs.points += dice_result["points"]
        elif dice_result["target"] == "APT" and dice_result["points"] != 0:
            apt_states = await self._get_apt_player_states(gs.id)
            for apt_pgs in apt_states:
                apt_pgs.points += dice_result["points"]
        elif dice_result["target"] == "ACTIVE" and dice_result["points"] != 0:
            # Bonus goes to the active player (who played the event)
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
        win = check_win(gs, all_player_states, target_card)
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

    async def _create_counter_window(self, gs: GameState, card: dict, player: Player):
        """Create a counter window PendingAction with expiry."""
        counter_name = parse_counter_from_footer(card.get("footer", ""))
        if counter_name:
            timeout_seconds = self.settings.COUNTER_WINDOW_MS / 1000
            pa = PendingAction(
                game_state_id=gs.id,
                action_type="counter_window",
                data={
                    "card": card,
                    "counter_name": counter_name,
                    "played_by": str(player.id),
                },
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=timeout_seconds),
            )
            self.db.add(pa)

    async def resolve_expired_counters(self, game_state_id: uuid.UUID) -> list[dict]:
        """Auto-resolve any expired counter windows. Returns list of resolved actions."""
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
            resolved.append({"action_id": str(pa.id), "card": pa.data.get("card", {})})
        if resolved:
            await self.db.flush()
        return resolved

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
        }
