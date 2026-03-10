import asyncio, json, httpx, logging, sys
from llm_bot_runner import run_bot

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
logger = logging.getLogger("Orchestrator")

API = "http://localhost:8001/api"

async def main():
    async with httpx.AsyncClient(timeout=30) as c:
        logger.info("① Creating room...")
        r = await c.post(f"{API}/rooms", json={"name": "SOC_Bot", "role": "SOC_LLM"})
        d = r.json()
        room, soc_id, soc_tok = d["room_code"], d["player_id"], d["token"]
        logger.info(f"   Room: {room}  (SOC host: {soc_id})")

        logger.info("② Pre-joining APT_LLM...")
        r2 = await c.post(f"{API}/rooms/{room}/join", json={"name": "APT_Bot", "role": "APT_LLM"})
        d2 = r2.json()
        apt_id, apt_tok = d2["player_id"], d2["token"]
        logger.info(f"   APT player_id: {apt_id}")

    print(f"\n┌─────────────────────────────────────────────────────────┐")
    print(f"│  Spectator URL: http://localhost:8001/room/{room}   │")
    print(f"└─────────────────────────────────────────────────────────┘\n")

    # Start bots in tasks
    t1 = asyncio.create_task(run_bot(room_code=room, my_role="SOC_LLM", bot_name="SOC_Bot", player_id=soc_id, token=soc_tok))
    t2 = asyncio.create_task(run_bot(room_code=room, my_role="APT_LLM", bot_name="APT_Bot", player_id=apt_id, token=apt_tok))

    await asyncio.sleep(2) # Give them a moment to connect

    # Wait for manual trigger
    print(">>> PAUSED. Bots are connected and waiting in lobby.")
    print(">>> Open the Spectator URL, then tell me 'START' in the chat.")
    
    # We use a loop to wait for a signal. In this environment, we'll wait for a specific input.
    while True:
        line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
        if "START" in line.upper():
            break
        await asyncio.sleep(0.5)

    async with httpx.AsyncClient() as c:
        logger.info("③ Starting game now...")
        r3 = await c.post(f"{API}/rooms/{room}/start?player_id={soc_id}")
        logger.info(f"   Start result: {r3.text}")

    try:
        # Wait for bots or timeout (increased for manual session)
        await asyncio.wait([t1, t2], timeout=600)
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        t1.cancel(); t2.cancel()

if __name__ == "__main__":
    asyncio.run(main())
