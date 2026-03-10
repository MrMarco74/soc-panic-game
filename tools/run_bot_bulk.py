import asyncio, json, httpx, logging, sys
from llm_bot_runner import run_bot

logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.FileHandler("bulk_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("BulkOrchestrator")

API = "http://localhost:8001/api"

async def run_single_match(match_num):
    logger.info(f"🚀 Starting Match #{match_num}")
    async with httpx.AsyncClient(timeout=30) as c:
        try:
            logger.info("① Creating room...")
            r = await c.post(f"{API}/rooms", json={"name": f"SOC_Bot_{match_num}", "role": "SOC_LLM"})
            d = r.json()
            room, soc_id, soc_tok = d["room_code"], d["player_id"], d["token"]
            logger.info(f"   Room: {room}  (SOC host: {soc_id})")

            logger.info("② Pre-joining APT_LLM...")
            r2 = await c.post(f"{API}/rooms/{room}/join", json={"name": f"APT_Bot_{match_num}", "role": "APT_LLM"})
            d2 = r2.json()
            apt_id, apt_tok = d2["player_id"], d2["token"]
            logger.info(f"   APT player_id: {apt_id}")
            
            # Start bots
            t1 = asyncio.create_task(run_bot(room_code=room, my_role="SOC_LLM", bot_name=f"SOC_Bot_{match_num}", player_id=soc_id, token=soc_tok))
            t2 = asyncio.create_task(run_bot(room_code=room, my_role="APT_LLM", bot_name=f"APT_Bot_{match_num}", player_id=apt_id, token=apt_tok))

            await asyncio.sleep(2) 

            logger.info("③ Starting game...")
            r3 = await c.post(f"{API}/rooms/{room}/start?player_id={soc_id}")
            logger.info(f"   Start: {r3.text}")

            # Wait for both bots to finish (they exit on GAME_OVER)
            # We use a large timeout because LLMs are slow.
            done, pending = await asyncio.wait([t1, t2], timeout=1800)
            
            for p in pending:
                p.cancel()
            
            logger.info(f"🏁 Match #{match_num} finished.")
            return True
        except Exception as e:
            logger.error(f"❌ Error in Match #{match_num}: {e}")
            return False

async def main():
    num_matches = 10
    successes = 0
    for i in range(1, num_matches + 1):
        if await run_single_match(i):
            successes += 1
        await asyncio.sleep(5) # Cooldown between matches
    
    logger.info(f"📊 Bulk test complete. {successes}/{num_matches} matches finished successfully.")

if __name__ == "__main__":
    asyncio.run(main())
