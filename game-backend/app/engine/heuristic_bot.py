import random
import logging
from typing import Dict, List, Optional
import uuid

logger = logging.getLogger(__name__)

class HeuristicBot:
    """
    A rule-based bot for SOC-PANIC.
    Supports different difficulty levels.
    """
    
    def __init__(self, difficulty: str = "standard"):
        self.difficulty = difficulty.lower()
        
    def decide_action(self, game_state: Dict, player_state: Dict) -> Dict:
        """
        Main decision entry point. 
        Returns an action dict like {'type': '...', 'data': {...}}
        """
        # PRIORITY: Dice Roll
        if game_state.get("pending_dice_roll"):
            return {"type": "dice_roll", "data": {}}

        phase = game_state.get("phase")
        role = player_state.get("role", "APT") # Default to APT
        
        if phase == "SETUP":
            return self._decide_setup_action(game_state, player_state)
        
        if self.difficulty == "hard":
            return self._decide_hard_action(game_state, player_state)
            
        if self.difficulty == "insane":
            return self._decide_insane_action(game_state, player_state)

        if phase == "BUDGET":
            return self._decide_budget_action(game_state, player_state)
        elif phase == "ACTION":
            sub_phase = game_state.get("stats", {}).get("sub_phase", "a")
            return self._decide_action_phase_action(game_state, player_state, sub_phase)
        elif phase == "CLEANUP":
            return {"type": "advance_phase", "data": {}}
        
        return {"type": "advance_phase", "data": {}}

    def _decide_budget_action(self, game_state: Dict, player_state: Dict) -> Dict:
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        role = player_state.get("role")
        
        # Check if hand is full
        if len(hand) >= 7:
            return {"type": "advance_phase", "data": {}}

        # Purchase Limit check (handled by engine, but good to know)
        buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(str(player_state["player_id"]), 0)
        if buys_this_round >= 3:
            return {"type": "advance_phase", "data": {}}

        if role in ("APT", "APT_LLM"):
            # APT Strategy
            if self.difficulty == "script_kiddie":
                cat = random.choice(["APT_TOOLS", "INSIDER"])
                return {"type": "buy_card", "data": {"category": cat}}
            
            # Standard/Hard APT
            if points >= 10:
                # Prioritize Target progress cards (Insider often helps)
                if random.random() < 0.6:
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
                else:
                    return {"type": "buy_card", "data": {"category": "INSIDER"}}
        else:
            # SOC Strategy
            if self.difficulty == "script_kiddie":
                cat = random.choice(["DEFENSE", "TOOL"])
                return {"type": "buy_card", "data": {"category": cat}}

            # Standard/Hard SOC
            if points >= 15:
                # Balance between points (Defense) and blocking (Tool)
                if points < 40 or random.random() < 0.5:
                    return {"type": "buy_card", "data": {"category": "DEFENSE"}}
                else:
                    return {"type": "buy_card", "data": {"category": "TOOL"}}

        return {"type": "advance_phase", "data": {}}

    def _decide_action_phase_action(self, game_state: Dict, player_state: Dict, sub_phase: str) -> Dict:
        role = player_state.get("role")
        hand = player_state.get("hand", [])
        points = player_state.get("points", 0)
        
        if sub_phase == "a": # SOC Pre-Action (Facedown)
            if role in ("SOC", "SOC_LLM"):
                # Play defense cards facedown
                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards and random.random() < 0.7:
                    return {"type": "play_card_facedown", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}
            return {"type": "advance_phase", "data": {}}

        if sub_phase == "b": # APT Attack
            if role in ("APT", "APT_LLM"):
                # Try to advance stage first if possible
                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    # Check if we have cards that help (simple heuristic: if we have cards, we try)
                    if random.random() < 0.4:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}

                # Play attack cards
                attack_cards = [c for c in hand if c.get("category") in ("APT_TOOLS", "INSIDER")]
                if attack_cards:
                    return {"type": "play_card", "data": {"card_instance_id": attack_cards[0]["instance_id"]}}
            return {"type": "advance_phase", "data": {}}

        if sub_phase == "c": # SOC Reaction
            if role in ("SOC", "SOC_LLM"):
                # Activate facedown cards or play directly
                facedown = game_state.get("stats", {}).get("facedown_cards", {}).get(str(player_state["player_id"]), [])
                if facedown:
                    return {"type": "activate_facedown_card", "data": {"card_instance_id": facedown[0]["instance_id"]}}
                
                # Direct play
                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards:
                    return {"type": "play_card", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}
            return {"type": "advance_phase", "data": {}}

        return {"type": "advance_phase", "data": {}}

    def _decide_setup_action(self, game_state: Dict, player_state: Dict) -> Dict:
        role = player_state.get("role")
        if role in ("APT", "APT_LLM"):
            choices = game_state.get("apt_target_choices", [])
            if choices:
                # Randomly pick a target
                target = random.choice(choices)
                return {"type": "apt_choose_target", "data": {"target_card_id": target["id"]}}
        return {"type": "advance_phase", "data": {}}

    def _decide_hard_action(self, game_state: Dict, player_state: Dict) -> Dict:
        """Enhanced logic for synergies, resource management and countering."""
        phase = game_state.get("phase")
        role = player_state.get("role", "APT")
        player_id = str(player_state.get("player_id"))
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        is_soc = role in ("SOC", "SOC_LLM")
        
        if phase == "BUDGET":
            # Hard bots save points for high-tier cards if they already have a decent hand
            if len(hand) >= 5 and points < 30:
                return {"type": "advance_phase", "data": {}}
            
            # Purchase Limit check
            buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(player_id, 0)
            if buys_this_round >= 3:
                return {"type": "advance_phase", "data": {}}

            # Prioritize Expansion Cards if points allow
            if is_soc:
                if points >= 30: # Look for Insurance
                    return {"type": "buy_card", "data": {"category": "TOOL"}}
                if points >= 15:
                    return {"type": "buy_card", "data": {"category": "DEFENSE"}}
            else:
                if points >= 35: # Look for Zero-Day
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
                if points >= 20: # Look for Spear Phishing
                    return {"type": "buy_card", "data": {"category": "INSIDER"}}
                if points >= 10:
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
            
            return {"type": "advance_phase", "data": {}}

        if phase == "ACTION":
            sub_phase = game_state.get("stats", {}).get("sub_phase", "a")
            
            if sub_phase == "a" and is_soc:
                # Play Insurance or Honeypot immediately if possible
                for card in hand:
                    if "insurance" in card.get("id", "").lower() or "honeypot" in card.get("id", "").lower():
                         return {"type": "play_card_facedown", "data": {"card_instance_id": card["instance_id"]}}

                # Play defense cards facedown (Baiting)
                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards:
                    return {"type": "play_card_facedown", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}
            
            if sub_phase == "b" and not is_soc:
                # APT: Prioritize Expansion Cards
                for card in hand:
                    # Zero-Day: Play if not at final stage
                    if "zeroday" in card.get("id", "").lower() and game_state.get("apt_target_stage", 0) < 5:
                        return {"type": "play_card", "data": {"card_instance_id": card["instance_id"]}}
                    # Spear Phishing: Play to block SOC
                    if "phishing" in card.get("id", "").lower():
                        return {"type": "play_card", "data": {"card_instance_id": card["instance_id"]}}

                # Normal Attack Logic
                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    # Hard APT only advances if it has a strong hand or points
                    if points > 20 or len(hand) > 3:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}
                
                attack_cards = [c for c in hand if c.get("category") in ("APT_TOOLS", "INSIDER")]
                if attack_cards:
                    return {"type": "play_card", "data": {"card_instance_id": attack_cards[0]["instance_id"]}}

            if sub_phase == "c" and is_soc:
                # SOC: Reaction - Use facedown cards efficiently
                facedown = game_state.get("stats", {}).get("facedown_cards", {}).get(player_id, [])
                if facedown:
                    # Activate Insurance/Honeypot/Defense
                    return {"type": "activate_facedown_card", "data": {"card_instance_id": facedown[0]["instance_id"]}}
                
                # Reactive Tools (Forensics, Auto-Response, etc.)
                reactive_tools = [c for c in hand if c.get("category") == "TOOL" and 
                                 ("forensic" in c.get("id", "").lower() or "auto" in c.get("id", "").lower())]
                if reactive_tools:
                    return {"type": "play_card", "data": {"card_instance_id": reactive_tools[0]["instance_id"]}}

                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards:
                    return {"type": "play_card", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}

            return {"type": "advance_phase", "data": {}}

        return {"type": "advance_phase", "data": {}}

    def _decide_insane_action(self, game_state: Dict, player_state: Dict) -> Dict:
        """Hyper-aggressive logic for AI Warfare expansion."""
        phase = game_state.get("phase")
        role = player_state.get("role", "APT")
        player_id = str(player_state.get("player_id"))
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        is_soc = role in ("SOC", "SOC_LLM")
        
        if phase == "BUDGET":
            # Insane bots ALWAYS buy 3 cards if they have points
            buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(player_id, 0)
            if buys_this_round >= 3 or len(hand) >= 7:
                return {"type": "advance_phase", "data": {}}

            if is_soc:
                cat = "TOOL" if random.random() < 0.6 else "DEFENSE"
            else:
                cat = "APT_TOOLS" if random.random() < 0.7 else "INSIDER"
            
            if points >= 5: # Basic cost
                return {"type": "buy_card", "data": {"category": cat}}
            
            return {"type": "advance_phase", "data": {}}

        if phase == "ACTION":
            sub_phase = game_state.get("stats", {}).get("sub_phase", "a")
            
            # Insane bots use the same base as Hard but with 100% commit
            if sub_phase == "b" and not is_soc:
                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    # ALWAYS try to advance if stage < 5
                    if current_stage < 5:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}

            return self._decide_hard_action(game_state, player_state)

        return {"type": "advance_phase", "data": {}}
