import requests
import time
import argparse
import logging
import json

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

API_URL = "http://localhost:8001/api"

def run_match(apt_difficulty="standard", soc_difficulty="standard"):
    logger.info(f"🚀 Starting Heuristic Match (APT: {apt_difficulty}, SOC: {soc_difficulty})")
    
    # 1. Create Room (as SPECTATOR)
    res = requests.post(f"{API_URL}/rooms", json={"name": "Host", "role": "SPECTATOR"})
    room_data = res.json()
    code = room_data["room_code"]
    host_id = room_data["player_id"]
    logger.info(f"Room created: {code}")

    # 2. Add APT Bot
    requests.post(f"{API_URL}/rooms/{code}/bot", json={"role": "APT", "difficulty": apt_difficulty})
    logger.info(f"APT Bot ({apt_difficulty}) added.")

    # 3. Add SOC Bot (optional, we could also use the Host as a player, but let's make it fully automated)
    requests.post(f"{API_URL}/rooms/{code}/bot", json={"role": "SOC", "difficulty": soc_difficulty})
    logger.info(f"SOC Bot ({soc_difficulty}) added.")

    # 4. Start Game
    requests.post(f"{API_URL}/rooms/{code}/start?player_id={host_id}")
    logger.info("Game started!")

    # 5. Monitor progress
    start_time = time.time()
    while True:
        res = requests.get(f"{API_URL}/rooms/{code}")
        data = res.json()
        
        status = data.get("status")
        gs = data.get("game_state")
        
        if status == "GAME_OVER" or (gs and gs.get("winner")):
            winner = gs.get("winner")
            reason = gs.get("win_reason")
            rounds = gs.get("round_number")
            duration = time.time() - start_time
            logger.info(f"🏆 Game Over! Winner: {winner} ({reason}) in {rounds} rounds.")
            
            # Write to a specific log
            with open("HeuristicWins.md", "a") as f:
                f.write(f"| {winner} | {reason} | {rounds} | {duration:.1f}s | {apt_difficulty} | {soc_difficulty} |\n")
            break
            
        time.sleep(2)
        if time.time() - start_time > 300: # 5 min timeout
            logger.warning("Match timed out!")
            break

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--matches", type=int, default=1)
    parser.add_argument("--apt", default="standard")
    parser.add_argument("--soc", default="standard")
    args = parser.parse_args()

    # Init log file (only if not exists)
    import os
    if not os.path.exists("HeuristicWins.md"):
        with open("HeuristicWins.md", "w") as f:
            f.write("# Heuristic Engine Results\n\n")
            f.write("| Winner | Reason | Rounds | Duration | APT Diff | SOC Diff |\n")
            f.write("|--------|--------|--------|----------|----------|----------|\n")

    for i in range(args.matches):
        run_match(args.apt, args.soc)
