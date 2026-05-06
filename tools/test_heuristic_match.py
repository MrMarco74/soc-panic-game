#!/usr/bin/env python3
import asyncio
import httpx
import logging
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
logger = logging.getLogger("TestMatch")

API = "http://localhost:8080/api"

async def run_test():
    async with httpx.AsyncClient(timeout=30) as client:
        # 1. Create Room (Host is SOC)
        logger.info("Creating room...")
        r = await client.post(f"{API}/rooms", json={"name": "Host", "role": "SOC"})
        if r.status_code != 200:
            logger.error(f"Failed to create room: {r.text}")
            return
        
        data = r.json()
        room_code = data["room_code"]
        host_id = data["player_id"]
        logger.info(f"Room created: {room_code}")

        # 2. Add APT Bot
        logger.info("Adding APT Bot...")
        r = await client.post(f"{API}/rooms/{room_code}/bot", json={"role": "APT", "difficulty": "hard"})
        if r.status_code != 200:
            logger.error(f"Failed to add APT bot: {r.text}")
            return
        logger.info("APT Bot added.")

        # 3. Add SOC Bot (Wait, host is already SOC, let's add another SOC bot if allowed)
        # Actually, let's just make the host start. The backend handles bots automatically.
        # But we need at least one APT and one SOC. We have Host (SOC) and Bot (APT).

        # 4. Start Game
        logger.info("Starting game...")
        r = await client.post(f"{API}/rooms/{room_code}/start?player_id={host_id}")
        if r.status_code != 200:
            logger.error(f"Failed to start game: {r.text}")
            return
        logger.info("Game started.")

        # 5. Monitor logs/state for 10 rounds of bot actions
        # Since the Host is human (me in this script), and we want it to be fully automated,
        # we should have added two bots and NO human? 
        # But create_room requires a host.
        # I'll just make the script "advance_phase" for the host whenever it's their turn.

        logger.info("Monitoring game...")
        for i in range(50):
            await asyncio.sleep(2)
            # Fetch room state
            r = await client.get(f"{API}/rooms/{room_code}")
            state = r.json()
            gs = state.get("game_state")
            if not gs:
                logger.info("Waiting for game state...")
                continue
            
            logger.info(f"Round {gs.get('round_number')} | Phase: {gs.get('phase')} | Status: {state.get('status')}")
            
            if state.get("status") == "GAME_OVER":
                logger.info(f"GAME OVER! Winner: {gs.get('winner')} | Reason: {gs.get('win_reason')}")
                break
            
            # Auto-advance for host
            if state.get("status") == "IN_GAME":
                # Check if host needs to advance phase
                # (In this simple test, we just always try to advance the host to keep things moving)
                logger.info("Host advancing phase...")
                r_adv = await client.post(f"{API}/rooms/{room_code}/advance?player_id={host_id}")
                if r_adv.status_code == 200:
                    res = r_adv.json()
                    if res.get("advanced"):
                        logger.info(f"Phase advanced to: {res.get('phase')}")
                else:
                    logger.debug(f"Advance call: {r_adv.text}")

if __name__ == "__main__":
    asyncio.run(run_test())
