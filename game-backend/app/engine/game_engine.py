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

        # Add target card to APT hand
        apt_player = await self._get_apt_player(gs)
        if apt_player:
            apt_pgs = await self._get_player_state(gs.id, apt_player.id)
            card = await self.db.get(Card, target_card_id)
            if card:
                apt_pgs.hand = [*apt_pgs.hand, self._card_to_hand_item(card)]

        await self._add_log(gs, "apt", "APT hat ein Ziel gewählt", ["APT", "GM"])
        await self._add_log(gs, "system", "Budget-Phase beginnt", ["SOC", "APT", "GM", "CYREM"])
        await self.db.commit()

    async def advance_phase(self, game_state_id: uuid.UUID) -> str:
        """Advance to the next game phase."""
        gs = await self.db.get(GameState, game_state_id)
        if not gs:
            raise ValueError("Game state not found")

        phase_order = ["BUDGET", "SHOP", "ACTION", "CLEANUP"]
        current_idx = phase_order.index(gs.phase) if gs.phase in phase_order else -1

        if current_idx == -1:
            raise ValueError(f"Cannot advance from phase {gs.phase}")

        next_idx = current_idx + 1
        if next_idx >= len(phase_order):
            # End of round -> new round
            await self._end_round(gs)
        else:
            gs.phase = phase_order[next_idx]
            await self._start_phase(gs)

        await self.db.commit()
        return gs.phase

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
        """Distribute income to all players."""
        player_states = await self._get_all_player_states(gs.id)

        for pgs in player_states:
            player = await self.db.get(Player, pgs.player_id)
            if not player:
                continue

            if player.role == "SOC" and not pgs.switched_to_apt:
                pgs.points += self.settings.SOC_INCOME
                await self._add_log(
                    gs, "soc",
                    f"{player.name} erhält +{self.settings.SOC_INCOME} Einkommen",
                    ["SOC", "GM", "CYREM"],
                )
            elif player.role == "APT" or pgs.switched_to_apt:
                pgs.points += self.settings.APT_INCOME
                await self._add_log(
                    gs, "apt",
                    f"APT erhält +{self.settings.APT_INCOME} Einkommen",
                    ["APT", "GM", "CYREM"],
                )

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
        return {"card": card, "effects": effects}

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

        # No dice: apply base cost directly
        if cost > 0:
            soc_states = await self._get_soc_player_states(gs.id)
            for soc_pgs in soc_states:
                soc_pgs.points -= cost
        elif cost < 0:
            pgs.points += abs(cost)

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
                gs.cost_multiplier *= effect.factor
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
        """Handle insider card being played — player switches to APT side."""
        effects_parsed = parse_card_effects(card.get("text", []), card.get("cost"))
        result_effects = []

        for effect in effects_parsed:
            if isinstance(effect, PointChange):
                await self._apply_point_change(gs, pgs, effect)
                result_effects.append({"type": "point_change", "target": effect.target, "amount": effect.amount})
            elif isinstance(effect, CostMultiplier):
                gs.cost_multiplier *= effect.factor
                result_effects.append({"type": "cost_multiplier", "factor": effect.factor})
            elif isinstance(effect, SkipTurn):
                result_effects.append({"type": "skip_turn", "target": effect.target})

        # Mark insider as triggered and switch player to APT
        pgs.insider_triggered = True
        pgs.switched_to_apt = True

        # Discard remaining hand (except the insider card itself, which is already played)
        pgs.hand = []

        # Counter window
        await self._create_counter_window(gs, card, player)

        await self._add_log(
            gs, "system",
            f"INSIDER! {player.name} wechselt auf die APT-Seite!",
            ["SOC", "APT", "GM", "CYREM"],
        )
        return {"card": card, "effects": result_effects, "insider_triggered": True}

    async def _play_tool(self, gs: GameState, pgs: PlayerGameState, player: Player, card: dict) -> dict:
        """Handle playing a SOC tool card."""
        cost = card.get("cost", 0)
        if cost > 0:
            pgs.points -= cost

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
                result_effects.append({"type": "draw_card", "count": effect.count})

        await self._add_log(
            gs, "soc",
            f"{player.name} setzt \"{card.get('title')}\" ein (Kosten: {cost})",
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
        stage_points = pts_per_stage * new_stage
        pgs.points += stage_points

        stage_info = next((s for s in stages if s["index"] == new_stage), {})
        stage_name = stage_info.get("name", f"Stage {new_stage}")

        await self._add_log(
            gs, "apt",
            f"APT erreicht Stage {new_stage} ({stage_name}) – +{stage_points} Punkte",
            ["APT", "GM", "CYREM"],
        )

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
                if card.get("category") == category:
                    recycled.append(card.get("id"))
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
