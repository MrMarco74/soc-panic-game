import asyncio, json, httpx, logging, sys, time, random, os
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
    
    # Randomize styles
    apt_style = random.choice(["aggressive", "tactical"])
    soc_style = random.choice(["defensive", "reactive"])
    
    with open("GameMoves.md", "a") as f:
        f.write(f"\n## Match #{match_num} (APT: {apt_style}, SOC: {soc_style})\n")
        f.write("| Room | Role | Action | Data |\n")
        f.write("|------|------|--------|------|\n")

    start_time = time.time()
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
            t1 = asyncio.create_task(run_bot(room_code=room, my_role="SOC_LLM", bot_name=f"SOC_Bot_{match_num}", player_id=soc_id, token=soc_tok, play_style=soc_style))
            t2 = asyncio.create_task(run_bot(room_code=room, my_role="APT_LLM", bot_name=f"APT_Bot_{match_num}", player_id=apt_id, token=apt_tok, play_style=apt_style))

            await asyncio.sleep(2) 

            logger.info("③ Starting game...")
            r3 = await c.post(f"{API}/rooms/{room}/start?player_id={soc_id}")
            logger.info(f"   Start: {r3.text}")

            done, pending = await asyncio.wait([t1, t2], timeout=1800, return_when=asyncio.FIRST_COMPLETED)
            
            for p in pending: p.cancel()
            await asyncio.sleep(2)
            
            r_final = await c.get(f"{API}/rooms/{room}")
            final_state = r_final.json().get("game_state", {})
            
            duration = time.time() - start_time
            winner = final_state.get("winner")
            
            result = {
                "match": match_num,
                "room": room,
                "winner": winner,
                "win_reason": final_state.get("win_reason"),
                "rounds": final_state.get("round_number"),
                "duration_sec": round(duration, 2),
                "apt_style": apt_style,
                "soc_style": soc_style
            }
            
            logger.info(f"🏁 Match #{match_num} finished: {result}")
            
            # Log result to GameWins.md
            with open("GameWins.md", "a") as f:
                f.write(f"| {match_num} | {room} | {winner} | {final_state.get('win_reason')} | {final_state.get('round_number')} | {round(duration, 2)}s | {apt_style} | {soc_style} |\n")
                
            return result
        except Exception as e:
            logger.error(f"❌ Error in Match #{match_num}: {e}")
            return None

async def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--matches", type=int, default=10)
    args = parser.parse_args()
    
    # Initialize Log Files
    if not os.path.exists("GameMoves.md"):
        with open("GameMoves.md", "w") as f:
            f.write("# SOC-PANIC Game Moves Protocol\n")
    
    with open("GameWins.md", "w") as f:
        f.write("# SOC-PANIC Game Statistics\n\n")
        f.write("| Match | Room | Winner | Reason | Rounds | Duration | APT Style | SOC Style |\n")
        f.write("|-------|------|--------|--------|--------|----------|-----------|-----------|\n")

    results = []
    for i in range(1, args.matches + 1):
        res = await run_single_match(i)
        if res: results.append(res)
        await asyncio.sleep(2)
    
    # Final Summary in log
    logger.info("Bulk Simulation Complete.")

if __name__ == "__main__":
    asyncio.run(main())
