import random
import logging
from typing import Dict, List, Optional
import uuid

# Import counter system logic (assuming we can import it or duplicate the needed parts)
# For simplicity, we'll just use a direct check here as the bot is heuristic.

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
        # PRIORITY 1: Dice Roll
        if game_state.get("pending_dice_roll"):
            return {"type": "dice_roll", "data": {}}

        # PRIORITY 2: Counter Window
        pending_counter = game_state.get("pending_counter")
        if pending_counter and pending_counter.get("is_my_turn"):
            return self._decide_counter_action(game_state, player_state, pending_counter)

        phase = game_state.get("phase")
        role = player_state.get("role", "APT")
        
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

    def _decide_counter_action(self, game_state: Dict, player_state: Dict, counter_info: Dict) -> Dict:
        """Decide whether to counter a hostile action."""
        hand = player_state.get("hand", [])
        counter_name = counter_info.get("counter_name")
        
        if not counter_name:
            return {"type": "decline_counter", "data": {}}

        # Basic heuristic: if we have a card that matches the group, use it!
        # In a real scenario, we'd use counter_system.find_counter_card
        # Here we do a simplified check for common group names or titles
        for card in hand:
            title = card.get("title", "").lower()
            slug = card.get("slug", "").lower()
            
            # Simple matching logic (should ideally import CARD_TO_COUNTER_GROUP)
            # But we can check if the counter name is in the card title or if it's a known match
            if counter_name.lower() in title or counter_name.lower() in slug.replace("-", " "):
                return {"type": "counter", "data": {"card_instance_id": card["instance_id"]}}

        return {"type": "decline_counter", "data": {}}

    def _decide_budget_action(self, game_state: Dict, player_state: Dict) -> Dict:
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        role = player_state.get("role")
        
        if len(hand) >= 7:
            return {"type": "advance_phase", "data": {}}

        buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(str(player_state["player_id"]), 0)
        if buys_this_round >= 3:
            return {"type": "advance_phase", "data": {}}

        if role in ("APT", "APT_LLM"):
            if points >= 10:
                if random.random() < 0.6:
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
                else:
                    return {"type": "buy_card", "data": {"category": "INSIDER"}}
        else:
            if points >= 15:
                if points < 40 or random.random() < 0.5:
                    return {"type": "buy_card", "data": {"category": "DEFENSE"}}
                else:
                    return {"type": "buy_card", "data": {"category": "TOOL"}}

        return {"type": "advance_phase", "data": {}}

    def _decide_action_phase_action(self, game_state: Dict, player_state: Dict, sub_phase: str) -> Dict:
        role = player_state.get("role")
        hand = player_state.get("hand", [])
        
        if sub_phase == "a":
            if role in ("SOC", "SOC_LLM"):
                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards and random.random() < 0.7:
                    return {"type": "play_card_facedown", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}
            return {"type": "advance_phase", "data": {}}

        if sub_phase == "b":
            if role in ("APT", "APT_LLM"):
                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    if random.random() < 0.4:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}

                attack_cards = [c for c in hand if c.get("category") in ("APT_TOOLS", "INSIDER")]
                if attack_cards:
                    return {"type": "play_card", "data": {"card_instance_id": attack_cards[0]["instance_id"]}}
            return {"type": "advance_phase", "data": {}}

        if sub_phase == "c":
            if role in ("SOC", "SOC_LLM"):
                facedown = game_state.get("stats", {}).get("facedown_cards", {}).get(str(player_state["player_id"]), [])
                if facedown:
                    return {"type": "activate_facedown_card", "data": {"card_instance_id": facedown[0]["instance_id"]}}
                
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
                target = random.choice(choices)
                return {"type": "apt_choose_target", "data": {"target_card_id": target["id"]}}
        return {"type": "advance_phase", "data": {}}

    def _decide_hard_action(self, game_state: Dict, player_state: Dict) -> Dict:
        phase = game_state.get("phase")
        role = player_state.get("role", "APT")
        player_id = str(player_state.get("player_id"))
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        is_soc = role in ("SOC", "SOC_LLM")
        
        if phase == "BUDGET":
            if len(hand) >= 5 and points < 30:
                return {"type": "advance_phase", "data": {}}
            
            buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(player_id, 0)
            if buys_this_round >= 3:
                return {"type": "advance_phase", "data": {}}

            if is_soc:
                if points >= 30:
                    return {"type": "buy_card", "data": {"category": "TOOL"}}
                if points >= 15:
                    return {"type": "buy_card", "data": {"category": "DEFENSE"}}
            else:
                if points >= 35:
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
                if points >= 20:
                    return {"type": "buy_card", "data": {"category": "INSIDER"}}
                if points >= 10:
                    return {"type": "buy_card", "data": {"category": "APT_TOOLS"}}
            
            return {"type": "advance_phase", "data": {}}

        if phase == "ACTION":
            sub_phase = game_state.get("stats", {}).get("sub_phase", "a")
            
            if sub_phase == "a" and is_soc:
                for card in hand:
                    # Look for specific high-value tools (by title/group)
                    if "deception" in card.get("title", "").lower() or "active defense" in card.get("title", "").lower():
                         return {"type": "play_card_facedown", "data": {"card_instance_id": card["instance_id"]}}

                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards:
                    return {"type": "play_card_facedown", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}
            
            if sub_phase == "b" and not is_soc:
                for card in hand:
                    if "zeroday" in card.get("id", "").lower() and game_state.get("apt_target_stage", 0) < 5:
                        return {"type": "play_card", "data": {"card_instance_id": card["instance_id"]}}

                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    if points > 20 or len(hand) > 3:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}
                
                attack_cards = [c for c in hand if c.get("category") in ("APT_TOOLS", "INSIDER")]
                if attack_cards:
                    return {"type": "play_card", "data": {"card_instance_id": attack_cards[0]["instance_id"]}}

            if sub_phase == "c" and is_soc:
                facedown = game_state.get("stats", {}).get("facedown_cards", {}).get(player_id, [])
                if facedown:
                    return {"type": "activate_facedown_card", "data": {"card_instance_id": facedown[0]["instance_id"]}}
                
                reactive_tools = [c for c in hand if c.get("category") == "TOOL" and 
                                 ("response" in c.get("title", "").lower() or "forensics" in c.get("title", "").lower())]
                if reactive_tools:
                    return {"type": "play_card", "data": {"card_instance_id": reactive_tools[0]["instance_id"]}}

                defense_cards = [c for c in hand if c.get("category") == "DEFENSE"]
                if defense_cards:
                    return {"type": "play_card", "data": {"card_instance_id": defense_cards[0]["instance_id"]}}

            return {"type": "advance_phase", "data": {}}

        return {"type": "advance_phase", "data": {}}

    def _decide_insane_action(self, game_state: Dict, player_state: Dict) -> Dict:
        phase = game_state.get("phase")
        role = player_state.get("role", "APT")
        player_id = str(player_state.get("player_id"))
        points = player_state.get("points", 0)
        hand = player_state.get("hand", [])
        is_soc = role in ("SOC", "SOC_LLM")
        
        if phase == "BUDGET":
            buys_this_round = game_state.get("stats", {}).get("buys_this_round", {}).get(player_id, 0)
            if buys_this_round >= 3 or len(hand) >= 7:
                return {"type": "advance_phase", "data": {}}

            if is_soc:
                cat = "TOOL" if random.random() < 0.6 else "DEFENSE"
            else:
                cat = "APT_TOOLS" if random.random() < 0.7 else "INSIDER"
            
            if points >= 5:
                return {"type": "buy_card", "data": {"category": cat}}
            
            return {"type": "advance_phase", "data": {}}

        if phase == "ACTION":
            sub_phase = game_state.get("stats", {}).get("sub_phase", "a")
            if sub_phase == "b" and not is_soc:
                current_stage = game_state.get("apt_target_stage", 0)
                if not game_state.get("stats", {}).get("stage_advanced_this_round"):
                    if current_stage < 5:
                        return {"type": "advance_stage", "data": {"target_stage": current_stage + 1}}

            return self._decide_hard_action(game_state, player_state)

        return {"type": "advance_phase", "data": {}}
