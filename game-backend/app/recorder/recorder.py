from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import aiofiles
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.db_models import Deck, GameState, Player, PlayerGameState
from app.recorder.schemas import (
    ActionRecord,
    GameSnapshot,
    PlayerSnapshot,
    RecordMetadata,
)

logger = logging.getLogger("recorder")


class GameRecorder:
    def __init__(self, recordings_dir: Path | str = "recordings"):
        self.recordings_dir = Path(recordings_dir)
        self._files: dict[str, Path] = {}  # game_id → file path
        self._turn_counters: dict[str, int] = {}  # game_id → turn number
        self._metadata: dict[str, RecordMetadata] = {}
        try:
            os.makedirs(self.recordings_dir, exist_ok=True)
        except PermissionError:
            logger.error("Cannot create recordings directory: %s", self.recordings_dir)

    async def start_game(
        self, game_id: str, room_code: str, player_ids: list[str]
    ) -> None:
        try:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            short_ids = "_".join(pid[:8] for pid in player_ids[:4])
            filename = f"{ts}_{short_ids}.jsonl"
            filepath = self.recordings_dir / filename

            self._files[game_id] = filepath
            self._turn_counters[game_id] = 0
            self._metadata[game_id] = RecordMetadata(
                room_code=room_code,
                all_player_ids=player_ids,
            )

            header = {
                "type": "game_start",
                "game_id": game_id,
                "room_code": room_code,
                "player_ids": player_ids,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            async with aiofiles.open(filepath, "w") as f:
                import json

                await f.write(json.dumps(header) + "\n")

            logger.info("Recording started: %s", filepath)
        except Exception:
            logger.exception("Failed to start recording for game %s", game_id)

    async def record_turn(
        self,
        game_id: str,
        player_id: str,
        player_role: str,
        action_type: str,
        action_data: dict,
        state_before: GameSnapshot,
        state_after: GameSnapshot,
        result: dict,
    ) -> None:
        if game_id not in self._files:
            return

        try:
            self._turn_counters[game_id] = self._turn_counters.get(game_id, 0) + 1
            turn_number = self._turn_counters[game_id]

            record = ActionRecord(
                game_id=game_id,
                turn_number=turn_number,
                timestamp=datetime.now(timezone.utc),
                player_id=player_id,
                player_role=player_role,
                action_type=action_type,
                action_data=action_data,
                state_before=state_before,
                state_after=state_after,
                result=result,
                metadata=self._metadata[game_id],
            )

            async with aiofiles.open(self._files[game_id], "a") as f:
                await f.write(record.model_dump_json() + "\n")

        except ValidationError:
            logger.exception("Validation error recording turn for game %s", game_id)
        except Exception:
            logger.exception("Failed to record turn for game %s", game_id)

    async def end_game(self, game_id: str) -> None:
        if game_id not in self._files:
            return

        try:
            summary = {
                "type": "game_end",
                "game_id": game_id,
                "total_turns": self._turn_counters.get(game_id, 0),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            import json

            async with aiofiles.open(self._files[game_id], "a") as f:
                await f.write(json.dumps(summary) + "\n")

            logger.info(
                "Recording ended: %s (%d turns)",
                self._files[game_id],
                self._turn_counters.get(game_id, 0),
            )
        except Exception:
            logger.exception("Failed to end recording for game %s", game_id)
        finally:
            self._files.pop(game_id, None)
            self._turn_counters.pop(game_id, None)
            self._metadata.pop(game_id, None)

    async def snapshot(self, db: AsyncSession, game_state_id) -> GameSnapshot | None:
        """Build a GameSnapshot from current DB state."""
        try:
            gs_result = await db.execute(
                select(GameState)
                .where(GameState.id == game_state_id)
                .options(
                    selectinload(GameState.player_states).selectinload(
                        PlayerGameState.player
                    ),
                    selectinload(GameState.decks),
                )
            )
            gs = gs_result.scalar_one_or_none()
            if not gs:
                return None

            player_snapshots = []
            for pgs in gs.player_states:
                player_snapshots.append(
                    PlayerSnapshot(
                        player_id=str(pgs.player_id),
                        name=pgs.player.name,
                        role=pgs.player.role,
                        points=pgs.points,
                        hand=pgs.hand or [],
                        played_cards=pgs.played_cards or [],
                        active_effects=pgs.active_effects or [],
                        insider_triggered=pgs.insider_triggered,
                        switched_to_apt=pgs.switched_to_apt,
                    )
                )

            decks_count = {
                deck.category: len(deck.card_ids or []) for deck in gs.decks
            }

            return GameSnapshot(
                round_number=gs.round_number,
                phase=gs.phase,
                cost_multiplier=gs.cost_multiplier,
                synergy_chain=gs.synergy_chain or [],
                apt_target_stage=gs.apt_target_stage,
                apt_target_card_id=gs.apt_target_card_id,
                players=player_snapshots,
                decks=decks_count,
            )
        except Exception:
            logger.exception("Failed to build snapshot")
            return None
