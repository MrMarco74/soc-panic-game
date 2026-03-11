#!/usr/bin/env python3
"""
SOC-PANIC Digital — LLM Bot Runner
====================================
Connects to a live game room as an AI player (SOC_LLM or APT_LLM),
listens to GameState updates over WebSockets, and queries the local
llama.cpp server on `gpuhost:11434` to drive tactical decisions.

Usage:
    python tools/llm_bot_runner.py --room <ROOM_CODE> --role <SOC_LLM|APT_LLM> [--name <BotName>]

Requires (in tools/.venv or system env):
    pip install websockets httpx
"""

import argparse
import asyncio
import json
import logging
import random
import re
import sys

import httpx
import websockets

# ──────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────

BACKEND_HTTP = "http://localhost:8001/api"
BACKEND_WS   = "ws://localhost:8001"
LLM_API      = "http://gpuhost:11434/v1/chat/completions"
# LLM_API      = "http://localhost:11434/v1/chat/completions"
LLM_MODEL    = "default"   # llama.cpp exposes only one model at a time
LLM_TEMP     = 0.2
LLM_TIMEOUT  = 60          # seconds before falling back to heuristic

log = logging.getLogger("LLMBotRunner")

# ──────────────────────────────────────────────────
# Role helpers
# ──────────────────────────────────────────────────

def is_soc(role: str) -> bool:
    return role in ("SOC", "SOC_LLM")

def is_apt(role: str) -> bool:
    return role in ("APT", "APT_LLM")


# ──────────────────────────────────────────────────
# Prompt Templates (extracted from prompts.md)
# ──────────────────────────────────────────────────

SYSTEM_APT = """Du bist der APT (Advanced Persistent Threat).
Dein Ziel: Infiltriere das SOC-Team und erreiche das finale Ziel (Stage 4).
Regeln:
1. Du spielst Karten aus deiner Hand ("action": "play_card").
2. Du kannst deinen Angriff vorantreiben ("action": "advance_stage"), wenn du genug Karten/Effekte hast.
3. In der BUDGET-Phase kannst du Karten kaufen ("action": "buy_card", "category": "APT_TOOLS" oder "INSIDER").
4. Wenn du fertig bist, beende deine Phase ("action": "advance_phase").
5. Antworte IMMER im JSON-Format.

Phasen-spezifische Aktionen:
- BUDGET Phase: Nur "buy_card" oder "advance_phase".
- ACTION Phase (3b): Nur "play_card", "advance_stage", "advance_phase".
- Andere Phasen: Nur "advance_phase".

Output Format (Must be a single JSON object):
{"thought": "reasons...", "action": "play_card", "instance_id": "..."}
{"thought": "reasons...", "action": "advance_stage", "target_stage": 1}
{"thought": "reasons...", "action": "buy_card", "category": "APT_TOOLS"}
{"thought": "reasons...", "action": "advance_phase"}
"""

SYSTEM_SOC = """Du bist das SOC (Security Operations Center).
Dein Ziel: Verteidige die Infrastruktur und überlebe alle Runden oder wirf den APT raus.
Regeln:
1. Du spielst Karten aus deiner Hand ("action": "play_card").
2. Du kannst verdeckte Karten legen ("action": "play_card_facedown").
3. Du kannst verdeckte Karten aktivieren ("action": "activate_facedown").
4. In der BUDGET-Phase kannst du Karten kaufen ("action": "buy_card", "category": "DEFENSE" oder "TOOL").
5. Wenn du fertig bist, beende deine Phase ("action": "advance_phase").
6. Antworte IMMER im JSON-Format.

Phasen-spezifische Aktionen:
- BUDGET Phase: Nur "buy_card" oder "advance_phase".
- ACTION Phase (3a): Nur "play_card_facedown" oder "advance_phase".
- ACTION Phase (3c): Nur "activate_facedown" oder "advance_phase".
- Andere Phasen: Nur "advance_phase".

Output Format (Must be a single JSON object):
{"thought": "reasons...", "action": "play_card_facedown", "instance_id": "..."}
{"thought": "reasons...", "action": "activate_facedown", "instance_id": "..."}
{"thought": "reasons...", "action": "buy_card", "category": "DEFENSE"}
{"thought": "reasons...", "action": "advance_phase"}
"""

TARGET_PROMPT = """Task: Choose your primary attack target.
Available Targets:
{targets_json}

Strategic Advice:
- Targets with fewer stages are easier to breach.
- Targets with higher points_per_stage are more rewarding.

Return ONLY a JSON object with the target_card_id:
{{"thought": "...", "target_card_id": "<id>"}}
"""

ACTION_PROMPT_APT = """Current Game State:
- Round: {round_number}/{max_rounds}
- Your Points (APT): {apt_points}
- SOC Points: {soc_points}
- Current Target Stage: {current_stage}
- Stage Advanced This Round: {stage_advanced}
- Your Hand:
{hand_json}

Task:
Decide your next move. You can play a card from your hand or advance the stage.
CRITICAL: You can only "advance_stage" ONCE per round. If stage_advanced is True, you MUST play a card or "advance_phase".
If you have no good moves, return "advance_phase" to end your turn.
"""

ACTION_PROMPT_SOC = """Current Game State:
- Round: {round_number}/{max_rounds}
- Your Points (SOC): {soc_points}
- APT Points: {apt_points}
- APT Current Stage: {current_stage}
- Your Hand:
{hand_json}
- Your Facedown Cards:
{facedown_json}

Task:
Sub-Phase is "{sub_phase}".
- If sub_phase == "a": Play a DEFENSE, TOOL, or MANAGEMENT card FACEDOWN to prepare a counter.
- If sub_phase == "c": Activate one of your facedown cards to neutralize the APT's attack, or pass.
If you have nothing useful to play, return "advance_phase".
"""

DISCARD_PROMPT = """Task: Your hand is too full. You must discard {discard_count} card(s).
Your Hand:
{hand_json}

Strategic Advice:
- Keep high-impact tools and stage-advancement cards.
- Discard duplicates or very cheap/weak cards.

Return ONLY a JSON object:
{"thought": "...", "action": "discard", "instance_ids": ["<uuid1>", "<uuid2>"]}
"""

BUDGET_PROMPT_APT = """Current Game State:
- Phase: BUDGET (Shop)
- Your Points (APT): {apt_points}
- Hand Size: {hand_size}/{hand_limit}
- Decks Available: APT_TOOLS (4 pts), INSIDER (4 pts), EVENT (3 pts), MANAGEMENT (3 pts)

Task:
Decide whether to buy a card or advance to the next phase. 
Note: Each card category has a base cost. Check if you can afford it.
If you have no points or don't want to buy anything, return "advance_phase".
"""

BUDGET_PROMPT_SOC = """Current Game State:
- Phase: BUDGET (Shop)
- Your Points (SOC): {soc_points}
- Hand Size: {hand_size}/{hand_limit}
- Decks Available: DEFENSE (5 pts), TOOL (4 pts), EVENT (3 pts), MANAGEMENT (3 pts)

Task:
Decide whether to buy a card or advance to the next phase.
Note: Each card category has a base cost. Check if you can afford it.
If you have no points or don't want to buy anything, return "advance_phase".
"""


# ──────────────────────────────────────────────────
# LLM Client
# ──────────────────────────────────────────────────

async def query_llm(system_prompt: str, user_prompt: str) -> dict | None:
    """Query the llama.cpp OpenAI-compatible API. Returns parsed JSON or None."""
    payload = {
        "model": LLM_MODEL,
        "temperature": LLM_TEMP,
        "max_tokens": 256,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT) as client:
            resp = await client.post(LLM_API, json=payload)
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
            log.debug("LLM raw response: %s", raw)
            # Extract JSON from the response (strip markdown fences etc.)
            json_match = re.search(r'\{.*\}', raw, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
    except Exception as exc:
        log.warning("LLM query failed: %s", exc)
    return None


# ──────────────────────────────────────────────────
# Heuristic Fallback AI
# ──────────────────────────────────────────────────

def heuristic_apt_action(state: dict) -> dict:
    """Fallback: pick the most expensive affordable card, else advance_phase."""
    hand = state.get("my_player", {}).get("hand", [])
    points = state.get("my_player", {}).get("points", 0)
    playable = [c for c in hand if (c.get("cost") or 0) <= points]
    if playable:
        card = max(playable, key=lambda c: c.get("cost", 0))
        return {"action": "play_card", "instance_id": card["instance_id"]}
    return {"action": "advance_phase"}


def heuristic_soc_action(state: dict, sub_phase: str) -> dict:
    """Fallback: in phase 3a play a random card facedown; in 3c pass."""
    hand = state.get("my_player", {}).get("hand", [])
    points = state.get("my_player", {}).get("points", 0)
    if sub_phase == "a":
        eligible = [
            c for c in hand
            if (c.get("cost") or 0) <= points
            and (c.get("category") or "").upper().replace(" ", "_")
            in ("DEFENSE", "TOOL", "MANAGEMENT")
        ]
        if eligible:
            card = random.choice(eligible)
            return {"action": "play_card_facedown", "instance_id": card["instance_id"]}
    elif sub_phase == "c":
        facedown = state.get("my_player", {}).get("played_cards", [])
        if facedown:
            card = facedown[0]
            return {"action": "activate_facedown", "instance_id": card["instance_id"]}
    return {"action": "advance_phase"}


# ──────────────────────────────────────────────────
# WebSocket Message Dispatcher
# ──────────────────────────────────────────────────

async def dispatch(ws, action: dict):
    """Send a game action through the WebSocket."""
    if action["action"] == "play_card":
        msg = {"type": "play_card", "data": {"card_instance_id": action["instance_id"]}}
    elif action["action"] == "play_card_facedown":
        msg = {"type": "play_card_facedown", "data": {"card_instance_id": action["instance_id"]}}
    elif action["action"] == "activate_facedown":
        msg = {"type": "activate_facedown", "data": {"card_instance_id": action["instance_id"]}}
    elif action["action"] == "advance_phase":
        msg = {"type": "advance_phase", "data": {}}
    elif action["action"] == "choose_target":
        msg = {"type": "choose_target", "data": {"target_card_id": action["target_card_id"]}}
    elif action["action"] == "buy_card":
        msg = {"type": "buy_card", "data": {"category": action.get("category")}}
    elif action["action"] == "advance_stage":
        msg = {"type": "advance_stage", "data": {"target_stage": action.get("target_stage", 1)}}
    elif action["action"] == "dice_roll":
        roll = random.randint(1, 6)
        log.info("🎲 Rolling dice: %d", roll)
        msg = {"type": "dice_roll", "data": {"roll": roll}}
    elif action["action"] == "discard":
        msg = {"type": "discard", "data": {"card_instance_ids": action.get("instance_ids", [])}}
    else:
        log.warning("Unknown action type: %s", action)
        return

    log.info("▶ Sending action: %s", msg)
    try:
        await ws.send(json.dumps(msg))
    except websockets.exceptions.ConnectionClosed:
        log.warning("Connection lost while sending action.")


# ──────────────────────────────────────────────────
# Card Resolver
# ──────────────────────────────────────────────────

def resolve_card_id(id_or_title: str, cards: list[dict]) -> str | None:
    """
    Tries to find a valid instance_id.
    1. Exact match for instance_id
    2. Exact match for title (case-insensitive)
    3. Fuzzy match for title
    """
    if not id_or_title or not cards:
        return None
    
    # 1. Exact instance_id match
    for c in cards:
        if c.get("instance_id") == id_or_title:
            return id_or_title
            
    # 2. Exact title match
    id_or_title_clean = id_or_title.strip().lower()
    for c in cards:
        if c.get("title", "").lower() == id_or_title_clean:
            return c.get("instance_id")
            
    # 3. Fuzzy match (title contains string)
    for c in cards:
        if id_or_title_clean in c.get("title", "").lower():
            return c.get("instance_id")
            
    return None


# ──────────────────────────────────────────────────
# Turn Decision Engine
# ──────────────────────────────────────────────────

async def decide_turn(ws, state: dict, my_role: str, last_error: str | None = None):
    """
    Core decision logic — called on every state_update when it's the bot's turn.
    """
    phase = state.get("phase", "")
    stats = state.get("stats") or {}
    sub_phase = stats.get("sub_phase", "a")
    my = state.get("my_player") or {}
    players = state.get("players") or []
    
    # ── GUARD: Check if we already acted on this phase/subphase ───────
    if my.get("phase_ready"):
        log.debug("Already marked as ready for phase %s. Skipping.", phase)
        return

    # ── SETUP: APT chooses target, SOC waits ─────────────────────
    if phase == "SETUP":
        if is_apt(my_role):
            choices = state.get("apt_target_choices") or []
            if choices:
                log.info("🎯 APT choosing target from %d options...", len(choices))
                prompt = TARGET_PROMPT.format(targets_json=json.dumps(choices, indent=2))
                response = await query_llm(SYSTEM_APT, prompt)
                if response and "target_card_id" in response:
                    log.info("LLM chose target: %s", response["target_card_id"])
                    await dispatch(ws, {"action": "choose_target", "target_card_id": response["target_card_id"]})
                else:
                    await dispatch(ws, {"action": "choose_target", "target_card_id": choices[0]["id"]})
            else:
                log.debug("SETUP — APT waiting for target choices...")
        else:
            log.debug("SETUP — SOC waiting for APT to choose target...")
        return

    # ── BUDGET: auto-advance phase ────────────────────────────────────
    if phase == "BUDGET":
        log.info("💰 Budget phase — Querying LLM...")
        hand_size = len(my.get("hand") or [])
        hand_limit = 7
        
        if is_apt(my_role):
            apt_points = my.get("points", 0)
            prompt = BUDGET_PROMPT_APT.format(
                apt_points=apt_points,
                hand_size=hand_size,
                hand_limit=hand_limit
            )
            response = await query_llm(SYSTEM_APT, prompt)
        else:
            soc_points = my.get("points", 0)
            prompt = BUDGET_PROMPT_SOC.format(
                soc_points=soc_points,
                hand_size=hand_size,
                hand_limit=hand_limit
            )
            response = await query_llm(SYSTEM_SOC, prompt)
        
        if response and "action" in response:
            log.info("LLM action: %s (%s)", response["action"], response.get("thought", ""))
            
            # Additional validation: buy_card ONLY in BUDGET phase
            if response["action"] == "buy_card" and phase != "BUDGET":
                 log.warning("LLM suggested buy_card in phase %s. Ignoring.", phase)
                 response["action"] = "advance_phase"
            
            if response["action"] == "buy_card" and hand_size >= hand_limit:
                log.warning("LLM tried to buy card but hand is full. Advancing phase.")
                response["action"] = "advance_phase"
            
            await dispatch(ws, response)
        else:
            log.info("LLM unavailable — advancing phase.")
            await dispatch(ws, {"action": "advance_phase"})
        return

    # ── EVENT: handle pending dice roll ───────────────────────────────
    if phase == "EVENT":
        pending = [a for a in (state.get("pending_actions") or []) if a.get("action_type") == "dice_roll"]
        if pending:
            pa = pending[0]
            if pa.get("data", {}).get("played_by") in (str(my.get("id")), None):
                await dispatch(ws, {"action": "dice_roll"})
                return
        # Otherwise advance to next phase
        await asyncio.sleep(1)
        await dispatch(ws, {"action": "advance_phase"})
        return

    # ── ACTION PHASE ──────────────────────────────────────────────────
    if phase == "ACTION":
        soc_points = sum(p.get("points", 0) for p in players if is_soc(p.get("role", "")))
        apt_points = sum(p.get("points", 0) for p in players if is_apt(p.get("role", "")))
        apt_target = state.get("apt_target") or {}
        current_stage = apt_target.get("current_stage", 0)
        hand = my.get("hand") or []
        hand_json = json.dumps(
            [{"instance_id": c.get("instance_id"), "title": c.get("title"), 
              "category": c.get("category"), "cost": c.get("cost")} for c in hand],
            indent=2
        )

        if is_apt(my_role) and sub_phase == "b":
            log.info("⚔️  APT Action turn (phase 3b). Querying LLM...")
            error_hint = f"\nWARNING: Your last action failed with error: {last_error}" if last_error else ""
            prompt = ACTION_PROMPT_APT.format(
                round_number=state.get("round_number", "?"),
                max_rounds=state.get("max_rounds", 8),
                apt_points=apt_points,
                soc_points=soc_points,
                current_stage=current_stage,
                stage_advanced=stats.get("stage_advanced_this_round", False),
                hand_json=hand_json,
            ) + error_hint
            response = await query_llm(SYSTEM_APT, prompt)
            if response and "action" in response:
                log.info("LLM action: %s (%s)", response["action"], response.get("thought", ""))
                # Resolve instance_id
                if response["action"] == "play_card":
                    real_id = resolve_card_id(response.get("instance_id"), hand)
                    if not real_id and hand:
                        log.warning("LLM provided invalid ID '%s' — picking first playable card.", response.get("instance_id"))
                        playable = [c for c in hand if (c.get("cost") or 0) <= apt_points]
                        real_id = playable[0]["instance_id"] if playable else None
                    
                    if real_id:
                        response["instance_id"] = real_id
                    else:
                        response["action"] = "advance_phase"
                
                await dispatch(ws, response)
            else:
                log.info("LLM unavailable — using heuristic.")
                await dispatch(ws, heuristic_apt_action(state))

        elif is_soc(my_role) and sub_phase in ("a", "c"):
            facedown = [
                c for c in (my.get("played_cards") or [])
                if c.get("facedown")
            ]
            facedown_json = json.dumps(
                [{"instance_id": c.get("instance_id"), "title": c.get("title")} for c in facedown],
                indent=2
            )
            log.info("🛡️  SOC Action turn (phase 3%s). Querying LLM...", sub_phase)
            error_hint = f"\nWARNING: Your last action failed with error: {last_error}" if last_error else ""
            prompt = ACTION_PROMPT_SOC.format(
                round_number=state.get("round_number", "?"),
                max_rounds=state.get("max_rounds", 8),
                soc_points=soc_points,
                apt_points=apt_points,
                current_stage=current_stage,
                hand_json=hand_json,
                facedown_json=facedown_json,
                sub_phase=sub_phase,
            ) + error_hint
            response = await query_llm(SYSTEM_SOC, prompt)
            if response and "action" in response:
                log.info("LLM action: %s (%s)", response["action"], response.get("thought", ""))
                
                # Resolve instance_id
                if response["action"] == "play_card_facedown":
                    real_id = resolve_card_id(response.get("instance_id"), hand)
                    if not real_id and hand:
                        log.warning("LLM provided invalid ID '%s' — picking first eligible hand card.", response.get("instance_id"))
                        eligible = [c for c in hand if (c.get("category") or "").upper().replace(" ", "_") in ("DEFENSE", "TOOL", "MANAGEMENT")]
                        real_id = eligible[0]["instance_id"] if eligible else None
                    if real_id:
                        response["instance_id"] = real_id
                    else:
                        response["action"] = "advance_phase"
                        
                elif response["action"] == "activate_facedown":
                    real_id = resolve_card_id(response.get("instance_id"), facedown)
                    if not real_id and facedown:
                        log.warning("LLM provided invalid ID '%s' — picking first facedown card.", response.get("instance_id"))
                        real_id = facedown[0]["instance_id"]
                    if real_id:
                        response["instance_id"] = real_id
                    else:
                        response["action"] = "advance_phase"
                
                await dispatch(ws, response)
            else:
                log.info("LLM unavailable — using heuristic.")
                await dispatch(ws, heuristic_soc_action(state, sub_phase))
        else:
            # Not our sub-phase in ACTION — do nothing, wait for state update
            log.debug("Sub-phase %s — not our turn, waiting...", sub_phase)
        return

    # ── CLEANUP: auto-advance phase ───────────────────────────────────
    if phase == "CLEANUP":
        log.info("🧹 Cleanup phase — marking ready...")
        await asyncio.sleep(1)
        await dispatch(ws, {"action": "advance_phase"})
        return


# ──────────────────────────────────────────────────
# Discard Handler
# ──────────────────────────────────────────────────

async def handle_discard(ws, state: dict, my_role: str):
    """Called when hand exceeds HAND_LIMIT. Pick cards to discard."""
    hand = state.get("my_player", {}).get("hand", [])
    hand_limit = 7
    discard_count = len(hand) - hand_limit
    if discard_count <= 0:
        return

    log.info("📤 Hand over limit — discarding %d card(s)...", discard_count)
    hand_json = json.dumps(
        [{"instance_id": c.get("instance_id"), "title": c.get("title"),
          "category": c.get("category"), "cost": c.get("cost")} for c in hand],
        indent=2
    )
    prompt = DISCARD_PROMPT.format(discard_count=discard_count, hand_json=hand_json)
    system = SYSTEM_APT if is_apt(my_role) else SYSTEM_SOC
    response = await query_llm(system, prompt)

    if response and "instance_ids" in response:
        ids = response["instance_ids"][:discard_count]
        await dispatch(ws, {"action": "discard", "instance_ids": ids})
    else:
        # Heuristic: discard the cheapest cards
        sorted_hand = sorted(hand, key=lambda c: c.get("cost", 0))
        ids = [c["instance_id"] for c in sorted_hand[:discard_count]]
        await dispatch(ws, {"action": "discard", "instance_ids": ids})


# ──────────────────────────────────────────────────
# Main Bot Loop
# ──────────────────────────────────────────────────

async def run_bot(room_code: str, my_role: str, bot_name: str,
                  player_id: str | None = None, token: str | None = None):
    """Main entry point — join the room and start the game loop."""
    log.info("🤖 Starting LLM Bot | Room: %s | Role: %s | Name: %s", room_code, my_role, bot_name)

    # 1. Join the room via HTTP API (skip if player_id/token already given)
    if not player_id or not token:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{BACKEND_HTTP}/rooms/{room_code}/join",
                                     json={"name": bot_name, "role": my_role})
            if resp.status_code != 200:
                log.error("Failed to join room: %s — %s", resp.status_code, resp.text)
                return
            data = resp.json()
        player_id = data["player_id"]
        token = data["token"]

    log.info("✅ Ready as %s (player_id=%s)", my_role, player_id)

    ws_url = f"{BACKEND_WS}/ws/{room_code}/{player_id}?token={token}"

    # Track state to avoid spamming/infinite loops
    last_state_sig: str | None = None
    last_state: dict | None = None
    last_error: str | None = None
    attempt_count: int = 0
    last_acted_phase: str | None = None
    last_acted_action: str | None = None

    async with websockets.connect(ws_url, ping_interval=20, ping_timeout=60) as ws:
        log.info("🔌 WebSocket connected.")

        async for raw_msg in ws:
            try:
                msg = json.loads(raw_msg)
            except json.JSONDecodeError:
                continue

            msg_type = msg.get("type", "")

            # ── Handle dice_needed event ──────────────────────────────
            if msg_type == "dice_needed":
                log.info("🎲 Dice needed event received.")
                await dispatch(ws, {"action": "dice_roll"})
                continue

            # ── Handle counter_window event ───────────────────────────
            if msg_type == "counter_window" and is_soc(my_role):
                log.info("⚡ Counter window opened — bot declines (no counter logic yet).")
                await asyncio.sleep(2)
                await ws.send(json.dumps({"type": "decline_counter", "data": {}}))
                continue

            # ── Handle game_over event ────────────────────────────────
            if msg_type == "game_over":
                winner = msg.get("data", {}).get("winner", "?")
                reason = msg.get("data", {}).get("reason", "")
                log.info("🏁 GAME OVER! Winner: %s — %s", winner, reason)
                break

            if msg_type == "error":
                last_error = msg.get("data", {}).get("message") or msg.get("data")
                log.error("❌ Backend error: %s", last_error)
                
                # If game is already over, don't bother retrying
                if "GAME_OVER" in str(last_error):
                    log.info("Game over according to error message. Stopping bot.")
                    break
                
                if last_state:
                    # Increment attempt count here too to avoid infinite retry loops on errors
                    attempt_count += 1
                    if attempt_count > 3:
                        log.warning("⚠️ Too many errors on same state — forcing advance_phase.")
                        await dispatch(ws, {"action": "advance_phase"})
                        attempt_count = 0 
                    else:
                        # Immediate retry with error context
                        await decide_turn(ws, last_state, my_role, last_error=last_error)
                continue

            if msg_type != "state_update":
                continue

            state = msg.get("data", {})
            last_state = state # Save for error retries
            phase = state.get("phase", "")
            stats = state.get("stats") or {}
            sub_phase = stats.get("sub_phase", "a")
            status = state.get("status", "")
            my_player = state.get("my_player") or {}
            phase_ready = my_player.get("phase_ready", False)

            log.debug("State update: status=%s phase=%s sub=%s phase_ready=%s",
                      status, phase, sub_phase, phase_ready)

            # ── Ignore if game not active yet ─────────────────────────
            if status not in ("IN_GAME",):
                continue
            if phase == "GAME_OVER":
                log.info("🏁 State is GAME_OVER. Stopping bot.")
                break
            if phase in ("LOBBY", "LOADING", ""):
                continue

            # ── Handle forced discard ─────────────────────────────────
            hand = my_player.get("hand") or []
            if len(hand) > 7:
                await handle_discard(ws, state, my_role)
                continue

            # ── Deduplicate ───────────────────────────────────────────
            if phase_ready:
                continue
                
            action_key = f"{phase}:{sub_phase}"
            if phase == "ACTION":
                action_key += f":pts={my_player.get('points',0)}:hand={len(hand)}"

            if phase == "EVENT":
                pending = [a for a in (state.get("pending_actions") or []) if a.get("action_type") == "dice_roll"]
                current_act = "dice_roll" if pending else "advance_phase"
            else:
                current_act = phase

            # ── Determine if it's our turn ────────────────────────────
            my_turn = False
            if phase == "SETUP" and is_apt(my_role):
                my_turn = bool(state.get("apt_target_choices"))
            elif phase in ("BUDGET", "CLEANUP", "EVENT"):
                my_turn = not phase_ready
            elif phase == "ACTION":
                if sub_phase == "a" and is_soc(my_role):
                    my_turn = True
                elif sub_phase == "b" and is_apt(my_role):
                    my_turn = True
                elif sub_phase == "c" and is_soc(my_role):
                    my_turn = True

            if not my_turn:
                continue

            # ── We are eligible — think and act ──────────────────────
            # Calculate state signature to detect if an action actually changed anything
            current_state_sig = f"{phase}:{sub_phase}:{my_player.get('points')}:{len(hand)}:{phase_ready}"
            if current_state_sig == last_state_sig and current_act == last_acted_action:
                attempt_count += 1
            else:
                attempt_count = 1
                last_error = None  # Reset error on new state
            
            last_state_sig = current_state_sig
            last_acted_phase = action_key
            last_acted_action = current_act

            if attempt_count > 3:
                log.warning("⚠️ Too many attempts on same state — forcing advance_phase.")
                await dispatch(ws, {"action": "advance_phase"})
                attempt_count = 0 
                continue

            await asyncio.sleep(1.5)  # Tiny delay to prevent race conditions
            await decide_turn(ws, state, my_role, last_error=last_error)

        log.info("🤖 Bot session ended.")


# ──────────────────────────────────────────────────
# CLI Entry Point
# ──────────────────────────────────────────────────

def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    parser = argparse.ArgumentParser(description="SOC-PANIC Digital — LLM Bot Runner")
    parser.add_argument("--room",      required=True,            help="6-character room code")
    parser.add_argument("--role",      required=True,            help="SOC_LLM or APT_LLM")
    parser.add_argument("--name",      default="LLM_Bot",        help="Bot display name")
    parser.add_argument("--player-id", default=None,             help="Existing player UUID (skips HTTP join)")
    parser.add_argument("--token",     default=None,             help="Existing auth token (skips HTTP join)")
    args = parser.parse_args()

    if args.role not in ("SOC_LLM", "APT_LLM"):
        print("ERROR: --role must be SOC_LLM or APT_LLM")
        sys.exit(1)

    try:
        asyncio.run(run_bot(
            room_code=args.room.upper(),
            my_role=args.role,
            bot_name=args.name,
            player_id=args.player_id,
            token=args.token,
        ))
    except KeyboardInterrupt:
        log.info("Bot stopped by user.")


if __name__ == "__main__":
    main()
