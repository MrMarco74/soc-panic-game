import pytest
import uuid
from unittest.mock import patch, AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.rooms import room_manager
from app.models.db_models import Player, Room

@pytest.mark.asyncio
async def test_llm_vs_llm_mode_in_dev():
    # Mock settings to be in dev mode
    with patch("app.rooms.room_manager._settings.ENV", "dev"):
        mock_db = AsyncMock(spec=AsyncSession)
        
        with patch("app.rooms.room_manager.secrets.token_urlsafe", return_value="test_token"):
            with patch("app.rooms.room_manager.generate_room_code", return_value="LLMVSL"):
                # 1. Create room as SOC_LLM
                mock_result = MagicMock()
                mock_result.scalar_one_or_none.return_value = None
                mock_db.execute.return_value = mock_result
                
                code, _, _ = await room_manager.create_room(mock_db, "SOC_Bot", "SOC_LLM")
                assert code == "LLMVSL"
                
                # 2. Join as APT_LLM
                mock_room = MagicMock(spec=Room)
                mock_room.id = uuid.uuid4()
                mock_room.room_code = "LLMVSL"
                mock_room.status = "LOBBY"
                
                mock_room_result = MagicMock()
                mock_room_result.scalar_one_or_none.return_value = mock_room
                
                mock_players_result = MagicMock()
                soc_bot = MagicMock(spec=Player)
                soc_bot.role = "SOC_LLM"
                mock_players_result.scalars.return_value.all.return_value = [soc_bot]
                
                mock_db.execute.side_effect = [mock_room_result, mock_players_result]
                
                _, llm_token = await room_manager.join_room(mock_db, "LLMVSL", "APT_Bot", "APT_LLM")
                assert llm_token == "test_token"

@pytest.mark.asyncio
async def test_llm_vs_llm_roles_not_allowed_in_prod():
    # Mock settings to be in prod mode
    with patch("app.rooms.room_manager._settings.ENV", "prod"):
        mock_db = AsyncMock(spec=AsyncSession)
        
        for role in ["SOC_LLM", "APT_LLM"]:
            with pytest.raises(ValueError, match=f"Ungültige Rolle: {role}"):
                await room_manager.join_room(mock_db, "TEST01", "Bot", role)
