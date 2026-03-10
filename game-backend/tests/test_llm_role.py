import pytest
import uuid
from unittest.mock import patch, AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.rooms import room_manager
from app.models.db_models import Player, Room

@pytest.mark.asyncio
async def test_llm_player_role_in_dev_mode():
    # Mock settings to be in dev mode
    with patch("app.rooms.room_manager._settings.ENV", "dev"):
        # Mock DB session
        mock_db = AsyncMock(spec=AsyncSession)
        
        # Mock room_manager calls that interact with DB
        with patch("app.rooms.room_manager.secrets.token_urlsafe", return_value="test_token"):
            with patch("app.rooms.room_manager.generate_room_code", return_value="TEST01"):
                # 1. Create room
                # Set up execute().scalar_one_or_none() as a sync mock
                mock_result = MagicMock()
                mock_result.scalar_one_or_none.return_value = None
                mock_db.execute.return_value = mock_result
                
                code, _, token = await room_manager.create_room(mock_db, "Human", "SOC")
                assert code == "TEST01"
                assert token == "test_token"
                
                # 2. Join room as LLM
                # First call to _get_room_by_code
                mock_room = MagicMock(spec=Room)
                mock_room.id = uuid.uuid4()
                mock_room.room_code = "TEST01"
                mock_room.status = "LOBBY"
                
                mock_room_result = MagicMock()
                mock_room_result.scalar_one_or_none.return_value = mock_room
                
                # Mock execute().scalars().all() for players check
                mock_players_result = MagicMock()
                host_player = MagicMock(spec=Player)
                host_player.role = "SOC"
                mock_players_result.scalars.return_value.all.return_value = [host_player]
                
                # Set side effects for sequential calls in join_room
                mock_db.execute.side_effect = [mock_room_result, mock_players_result]
                
                _, llm_token = await room_manager.join_room(mock_db, "TEST01", "Bot", "LLM")
                assert llm_token == "test_token"

@pytest.mark.asyncio
async def test_llm_player_role_not_allowed_in_prod():
    # Mock settings to be in prod mode
    with patch("app.rooms.room_manager._settings.ENV", "prod"):
        mock_db = AsyncMock(spec=AsyncSession)
        
        # Adding LLM should fail in _validate_role
        with pytest.raises(ValueError, match="Ungültige Rolle: LLM"):
            await room_manager.join_room(mock_db, "TEST01", "Bot", "LLM")
