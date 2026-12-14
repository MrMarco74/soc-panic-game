#!/usr/bin/env python3
"""
SOC-PANIC Digital — LLM Bot Runner
====================================
Connects to a live game room as an AI player (SOC_LLM or APT_LLM),
listens to GameState updates over WebSockets, and queries the local
LLM server to drive tactical decisions.
"""

import argparse
import asyncio
import json
import logging
import random
import re
import sys
import os

import httpx
import websockets

from llm_prompts_advanced import (
    SYSTEM_APT_BASE, SYSTEM_SOC_BASE, PLAY_STYLES,
    ACTION_PROMPT_APT, ACTION_PROMPT_SOC, BUDGET_PROMPT,
    TARGET_PROMPT, DISCARD_PROMPT
)

# ──────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────

BACKEND_HTTP = "http://localhost:8001/api"
BACKEND_WS   = "ws://localhost:8001"
LLM_API      = "https://llmproxy.internal.example.org:11435/v1/chat/completions"
LLM_MODEL    = "gemma4:12b-it-qat"
LLM_TOKEN    = os.environ.get("LLMPROXY_TOKEN", "")
LLM_TEMP     = 0.3
LLM_TIMEOUT  = 120

log = logging.getLogger("LLMBotRunner")

# ──────────────────────────────────────────────────
# Role helpers
# ──────────────────────────────────────────────────

def is_soc(role: str) -> bool:
    return role in ("SOC", "SOC_LLM")

def is_apt(role: str) -> bool:
    return role in ("APT", "APT_LLM")

# ──────────────────────────────────────────────────
# LLM Client
# ──────────────────────────────────────────────────

async def query_llm(system_prompt: str, user_prompt: str) -> dict | None:
    """Query the local LLM API. Returns parsed JSON or None."""
    payload = {
        "model": LLM_MODEL,
        "temperature": LLM_TEMP,
        "max_tokens": 512,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {LLM_TOKEN}"} if LLM_TOKEN else {}
    try:
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT) as client:
            resp = await client.post(LLM_API, json=payload, headers=headers)
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
            log.debug("[%s] LLM raw response: %s", LLM_MODEL, raw[:200] + "..." if len(raw) > 200 else raw)
            # Find JSON block (even if preceded by <think> blocks)
            json_match = re.search(r'(\{.*\})', raw, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group(1))
                except json.JSONDecodeError as e:
                    log.error("JSON decode error: %s | Content: %s", e, raw)
    except Exception as exc:
        log.warning("LLM query failed: %s", exc)
    return None

# ──────────────────────────────────────────────────
# WebSocket Message Dispatcher
# ──────────────────────────────────────────────────

async def dispatch(ws, action: dict, room_code: str, my_role: str):
    """Send a game action through the WebSocket and log it."""
    msg_type = action.get("action")
    if msg_type == "play_card":
        msg = {"type": "play_card", "data": {"card_instance_id": action["instance_id"]}}
    elif msg_type == "play_card_facedown":
        msg = {"type": "play_card_facedown", "data": {"card_instance_id": action["instance_id"]}}
    elif msg_type == "activate_facedown":
        msg = {"type": "activate_facedown", "data": {"card_instance_id": action["instance_id"]}}
    elif msg_type == "advance_phase":
        msg = {"type": "advance_phase", "data": {}}
    elif msg_type == "choose_target":
        msg = {"type": "choose_target", "data": {"target_card_id": action["target_card_id"]}}
    elif msg_type == "buy_card":
        msg = {"type": "buy_card", "data": {"category": action.get("category")}}
    elif msg_type == "advance_stage":
        msg = {"type": "advance_stage", "data": {"target_stage": action.get("target_stage", 1)}}
    elif msg_type == "dice_roll":
        roll = random.randint(1, 6)
        log.info("🎲 Rolling dice: %d", roll)
        msg = {"type": "dice_roll", "data": {"roll": roll}}
    elif msg_type == "discard":
        msg = {"type": "discard", "data": {"card_instance_ids": action.get("instance_ids", [])}}
    else:
        log.warning("Unknown action type: %s", action)
        return

    log.info("▶ [%s] %s: Sending action: %s", room_code, my_role, msg)
    
    # Log to GameMoves.md
    try:
        with open("GameMoves.md", "a") as f:
            f.write(f"| {room_code} | {my_role} | {msg.get('type')} | {json.dumps(msg.get('data'))} |\n")
    except Exception as e:
        log.warning("Could not log move: %s", e)

    try:
        await ws.send(json.dumps(msg))
    except websockets.exceptions.ConnectionClosed:
        log.warning("Connection lost while sending action.")

# ──────────────────────────────────────────────────
# Card Resolver
# ──────────────────────────────────────────────────

def resolve_card_id(id_or_title: str, cards: list[dict]) -> str | None:
    if not id_or_title or not cards: return None
    for c in cards:
        if c.get("instance_id") == id_or_title: return id_or_title
    id_or_title_clean = id_or_title.strip().lower()
    for c in cards:
        if c.get("title", "").lower() == id_or_title_clean: return c.get("instance_id")
    for c in cards:
        if id_or_title_clean in c.get("title", "").lower(): return c.get("instance_id")
    return None

# ──────────────────────────────────────────────────
# Turn Decision Engine
# ──────────────────────────────────────────────────

async def decide_turn(ws, state: dict, my_role: str, room_code: str, play_style: str = "default", last_error: str = None):
    phase = state.get("phase")
    players = state.get("players", [])
    my = state.get("my_player", {})
    stats = state.get("stats") or {}
    sub_phase = stats.get("sub_phase", "a")

    if my.get("phase_ready"):
        log.debug("[%s] Already ready for phase %s. Skipping.", room_code, phase)
        return

    side = "APT" if is_apt(my_role) else "SOC"
    style_desc = PLAY_STYLES.get(side, {}).get(play_style, "Standard-Spielweise.")
    system_prompt = (SYSTEM_APT_BASE if is_apt(my_role) else SYSTEM_SOC_BASE).format(play_style_desc=style_desc)

    log.info("[%s] %s turn | Phase: %s | Sub: %s | Points: %s", room_code, side, phase, sub_phase, my.get("points"))

    if phase == "SETUP":
        if is_apt(my_role):
            choices = state.get("apt_target_choices") or []
            if choices:
                prompt = TARGET_PROMPT.format(targets_json=json.dumps(choices, indent=2))
                response = await query_llm(system_prompt, prompt)
                target_id = response.get("target_card_id") if response else choices[0]["id"]
                await dispatch(ws, {"action": "choose_target", "target_card_id": target_id}, room_code, my_role)
        return

    if phase == "BUDGET":
        hand_size = len(my.get("hand") or [])
        prompt = BUDGET_PROMPT.format(
            points=my.get("points", 0),
            hand_size=hand_size,
            cost_multiplier=state.get("cost_multiplier", 1.0),
            categories="APT_TOOLS, INSIDER" if is_apt(my_role) else "DEFENSE, TOOL"
        )
        response = await query_llm(system_prompt, prompt)
        if response and response.get("action") == "buy_card" and hand_size < 7:
            await dispatch(ws, response, room_code, my_role)
        else:
            await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
        return

    if phase == "EVENT":
        pending = [a for a in (state.get("pending_actions", [])) if a.get("action_type") == "dice_roll"]
        if pending and pending[0].get("data", {}).get("played_by") in (str(my.get("id")), None):
            await dispatch(ws, {"action": "dice_roll"}, room_code, my_role)
        else:
            await asyncio.sleep(1)
            await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
        return

    if phase == "ACTION":
        soc_points = sum(p.get("points", 0) for p in players if is_soc(p.get("role", "")))
        apt_points = sum(p.get("points", 0) for p in players if is_apt(p.get("role", "")))
        apt_target = state.get("apt_target") or {}
        hand = my.get("hand") or []
        hand_json = json.dumps([{"instance_id": c.get("instance_id"), "title": c.get("title"), "cost": c.get("cost")} for c in hand], indent=2)

        if is_apt(my_role) and sub_phase == "b":
            prompt = ACTION_PROMPT_APT.format(
                round_number=state.get("round_number", "?"), max_rounds=state.get("max_rounds", 8),
                apt_points=apt_points, soc_points=soc_points, current_stage=apt_target.get("current_stage", 0),
                stage_advanced=stats.get("stage_advanced_this_round", False), hand_json=hand_json
            ) + (f"\nWARNING: Last error: {last_error}" if last_error else "")
            response = await query_llm(system_prompt, prompt)
            if response and response.get("action") == "play_card":
                real_id = resolve_card_id(response.get("instance_id"), hand)
                if real_id: await dispatch(ws, {"action": "play_card", "instance_id": real_id}, room_code, my_role)
                else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
            elif response: await dispatch(ws, response, room_code, my_role)
            else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)

        if is_soc(my_role) and sub_phase in ("a", "c"):
            facedown = [c for c in (my.get("played_cards") or []) if c.get("facedown")]
            facedown_json = json.dumps([{"instance_id": c.get("instance_id"), "title": c.get("title")} for c in facedown], indent=2)
            prompt = ACTION_PROMPT_SOC.format(
                round_number=state.get("round_number", "?"), max_rounds=state.get("max_rounds", 8),
                soc_points=soc_points, apt_points=apt_points, current_stage=apt_target.get("current_stage", 0),
                hand_json=hand_json, facedown_json=facedown_json, sub_phase=sub_phase
            ) + (f"\nWARNING: Last error: {last_error}" if last_error else "")
            response = await query_llm(system_prompt, prompt)
            if response:
                action_type = response.get("action")
                if action_type == "play_card_facedown":
                    real_id = resolve_card_id(response.get("instance_id"), hand)
                    if real_id: await dispatch(ws, {"action": "play_card_facedown", "instance_id": real_id}, room_code, my_role)
                    else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                elif action_type == "activate_facedown":
                    real_id = resolve_card_id(response.get("instance_id"), facedown)
                    if real_id: await dispatch(ws, {"action": "activate_facedown", "instance_id": real_id}, room_code, my_role)
                    else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                elif action_type == "play_card" and sub_phase == "a":
                    # LLM tried play_card in 3a — fix it to play_card_facedown
                    real_id = resolve_card_id(response.get("instance_id"), hand)
                    if real_id: await dispatch(ws, {"action": "play_card_facedown", "instance_id": real_id}, room_code, my_role)
                    else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                else: await dispatch(ws, response, room_code, my_role)
            else: await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
        return

    if phase == "CLEANUP":
        await asyncio.sleep(1)
        await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)

# ──────────────────────────────────────────────────
# Discard Handler
# ──────────────────────────────────────────────────

async def handle_discard(ws, state: dict, my_role: str, room_code: str, play_style: str = "default"):
    hand = state.get("my_player", {}).get("hand", [])
    discard_count = len(hand) - 7
    if discard_count <= 0: return
    hand_json = json.dumps([{"instance_id": c.get("instance_id"), "title": c.get("title"), "cost": c.get("cost")} for c in hand], indent=2)
    style_desc = PLAY_STYLES.get("APT" if is_apt(my_role) else "SOC", {}).get(play_style, "Standard.")
    system_prompt = (SYSTEM_APT_BASE if is_apt(my_role) else SYSTEM_SOC_BASE).format(play_style_desc=style_desc)
    prompt = DISCARD_PROMPT.format(discard_count=discard_count, hand_json=hand_json)
    response = await query_llm(system_prompt, prompt)
    ids = response.get("instance_ids", [])[:discard_count] if response else [c["instance_id"] for c in sorted(hand, key=lambda c: c.get("cost", 0))[:discard_count]]
    await dispatch(ws, {"action": "discard", "instance_ids": ids}, room_code, my_role)

# ──────────────────────────────────────────────────
# Main Bot Loop
# ──────────────────────────────────────────────────

async def run_bot(room_code: str, my_role: str, bot_name: str, player_id=None, token=None, play_style="default"):
    if not player_id or not token:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{BACKEND_HTTP}/rooms/{room_code}/join", json={"name": bot_name, "role": my_role})
            if resp.status_code != 200: return
            d = resp.json()
            player_id, token = d["player_id"], d["token"]

    ws_url = f"{BACKEND_WS}/ws/{room_code}/{player_id}?token={token}"
    last_sig, last_act, last_err, attempts = None, None, None, 0
    state = {}

    async with websockets.connect(ws_url, ping_interval=20, ping_timeout=60) as ws:
        async for raw in ws:
            msg = json.loads(raw)
            mtype, data = msg.get("type"), msg.get("data", {})
            
            if mtype == "dice_needed":
                await dispatch(ws, {"action": "dice_roll"}, room_code, my_role)
            elif mtype == "counter_window" and is_soc(my_role):
                await asyncio.sleep(1); await ws.send(json.dumps({"type": "decline_counter", "data": {}}))
            elif mtype == "game_over":
                log.info("[%s] 🏁 Received game_over message. Stopping.", room_code)
                break
            elif mtype == "error":
                last_err = data.get("message") or str(data)
                log.warning("[%s] ❌ Backend error: %s", room_code, last_err)
                if "GAME_OVER" in last_err: break
                attempts += 1
                if "Hand voll" in last_err or "nur in der BUDGET" in last_err or "Limit erreicht" in last_err:
                    await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                    attempts = 0
                elif attempts > 3:
                    await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                    attempts = 0
            elif mtype == "state_update":
                state = data

            # Process state logic
            if state and mtype in ("state_update", "error"):
                phase, status, my = state.get("phase"), state.get("status"), state.get("my_player", {})
                stats = state.get("stats") or {}
                sub_phase = stats.get("sub_phase", "a")
                
                if status != "IN_GAME" or phase in ("LOBBY", "LOADING"): continue
                if phase == "GAME_OVER":
                    log.info("[%s] 🏁 State is GAME_OVER. Stopping bot.", room_code)
                    break
                
                if len(my.get("hand", [])) > 7:
                    await handle_discard(ws, state, my_role, room_code, play_style)
                    continue
                
                if my.get("phase_ready"):
                    continue
                
                cur_act = "dice_roll" if [a for a in (state.get("pending_actions", [])) if a.get("action_type") == "dice_roll"] else phase
                sig = f"{phase}:{sub_phase}:{my.get('points')}:{len(my.get('hand', []))}"
                
                if mtype == "state_update":
                    if sig == last_sig and cur_act == last_act:
                        attempts += 1
                    else:
                        attempts, last_err = 1, None
                    last_sig, last_act = sig, cur_act
                
                if attempts > 15:
                    log.warning("[%s] ⚠️ State stuck — forcing advance_phase.", room_code)
                    await dispatch(ws, {"action": "advance_phase"}, room_code, my_role)
                    attempts = 0
                    continue
                
                my_turn = False
                if phase == "SETUP" and is_apt(my_role):
                    my_turn = bool(state.get("apt_target_choices"))
                elif phase in ("BUDGET", "CLEANUP", "EVENT"):
                    my_turn = not my.get("phase_ready")
                elif phase == "ACTION":
                    my_turn = (sub_phase == "a" and is_soc(my_role)) or (sub_phase == "b" and is_apt(my_role)) or (sub_phase == "c" and is_soc(my_role))
                
                if my_turn and (attempts == 1 or last_err):
                    await asyncio.sleep(1)
                    await decide_turn(ws, state, my_role, room_code, play_style, last_err)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--room", required=True); p.add_argument("--role", required=True)
    p.add_argument("--name", default="LLM_Bot"); p.add_argument("--style", default="default")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_bot(args.room.upper(), args.role, args.name, play_style=args.style))

if __name__ == "__main__": main()
