import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from app.services.llm_service import LLMService
from app.config import settings

@pytest.fixture
def llm_service():
    return LLMService()

@pytest.mark.asyncio
async def test_start_service(llm_service):
    with patch.object(llm_service, '_run_ssh_command', new_callable=AsyncMock) as mock_ssh:
        mock_ssh.return_value = ""
        await llm_service.start()
        mock_ssh.assert_called_once_with(f"systemctl start {settings.LLM_SYSTEMD_SERVICE}")

@pytest.mark.asyncio
async def test_stop_service(llm_service):
    with patch.object(llm_service, '_run_ssh_command', new_callable=AsyncMock) as mock_ssh:
        mock_ssh.return_value = ""
        await llm_service.stop()
        mock_ssh.assert_called_once_with(f"systemctl stop {settings.LLM_SYSTEMD_SERVICE}")

@pytest.mark.asyncio
async def test_get_status(llm_service):
    with patch.object(llm_service, '_run_ssh_command', new_callable=AsyncMock) as mock_ssh:
        # Mock status call
        mock_ssh.side_effect = [
            "Active: active (running)",
            'Environment="MODEL=/models/test-model.gguf"'
        ]
        status = await llm_service.get_status()
        assert status["active"] is True
        assert status["model"] == "test-model.gguf"

@pytest.mark.asyncio
async def test_list_models(llm_service):
    with patch.object(llm_service, '_run_ssh_command', new_callable=AsyncMock) as mock_ssh:
        mock_ssh.return_value = "model1.gguf\nmodel2.gguf\nnot-a-model.txt"
        models = await llm_service.list_models()
        assert "model1.gguf" in models
        assert "model2.gguf" in models
        assert "not-a-model.txt" not in models

@pytest.mark.asyncio
async def test_load_model(llm_service):
    with patch.object(llm_service, 'list_models', new_callable=AsyncMock) as mock_list:
        mock_list.return_value = ["model1.gguf"]
        with patch.object(llm_service, '_run_ssh_command', new_callable=AsyncMock) as mock_ssh:
            mock_ssh.return_value = ""
            await llm_service.load_model("model1.gguf")
            
            # Check if sed and daemon-reload were called
            cmds = [call.args[0] for call in mock_ssh.call_args_list]
            assert any("sed" in cmd for cmd in cmds)
            assert any("daemon-reload" in cmd for cmd in cmds)
            assert any(f"restart {settings.LLM_SYSTEMD_SERVICE}" in cmd for cmd in cmds)
