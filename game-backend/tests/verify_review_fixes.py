from app.config import Settings
from app.rooms.room_manager import _check_role_limits
import pytest

def test_settings_player_limits():
    settings = Settings()
    assert settings.MAX_SOC_PLAYERS == 4
    assert settings.MAX_APT_PLAYERS == 1
    assert settings.MAX_GM_PLAYERS == 1
    assert settings.MAX_CYREM_PLAYERS == 1
    print("Settings verified.")

class MockPlayer:
    def __init__(self, role):
        self.role = role

def test_room_manager_limits():
    # 4 SOC players already in room
    existing = [MockPlayer("SOC") for _ in range(4)]
    
    # This should fail
    try:
        _check_role_limits(existing, "SOC")
        assert False, "Should have raised ValueError for SOC limit"
    except ValueError as e:
        assert "Maximal 4 SOC-Spieler" in str(e)
        print("SOC limit check verified.")

    # 1 APT already in room
    existing = [MockPlayer("APT")]
    try:
        _check_role_limits(existing, "APT")
        assert False, "Should have raised ValueError for APT limit"
    except ValueError as e:
        assert "Es gibt bereits einen APT-Spieler" in str(e)
        print("APT limit check verified.")

if __name__ == "__main__":
    test_settings_player_limits()
    test_room_manager_limits()
    print("All backend checks passed!")
