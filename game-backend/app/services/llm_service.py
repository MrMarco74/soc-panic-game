import asyncio
import re
import subprocess
import logging
from typing import List, Optional, Dict
from app.config import settings

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self):
        self.host = settings.LLM_SSH_HOST
        self.service_name = settings.LLM_SYSTEMD_SERVICE
        self.model_path = settings.MODEL_SEARCH_PATH

    async def _run_ssh_command(self, cmd: str) -> str:
        """Run a command on the remote host via SSH."""
        full_cmd = ["ssh", self.host, cmd]
        process = await asyncio.create_subprocess_exec(
            *full_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            error_msg = stderr.decode().strip()
            logger.error(f"SSH command failed: {cmd} - Error: {error_msg}")
            raise RuntimeError(f"Remote command failed: {error_msg}")
        return stdout.decode().strip()

    async def start(self) -> str:
        """Start the llama-server service."""
        return await self._run_ssh_command(f"systemctl start {self.service_name}")

    async def stop(self) -> str:
        """Stop the llama-server service."""
        return await self._run_ssh_command(f"systemctl stop {self.service_name}")

    async def restart(self) -> str:
        """Restart the llama-server service."""
        return await self._run_ssh_command(f"systemctl restart {self.service_name}")

    async def get_status(self) -> Dict:
        """Get the status of the llama-server service."""
        try:
            status_text = await self._run_ssh_command(f"systemctl status {self.service_name} --no-pager")
            is_active = "Active: active (running)" in status_text
        except Exception:
            is_active = False
            status_text = "Service is not running"

        # Try to find currently loaded model from service file
        try:
            service_file = await self._run_ssh_command(f"cat /etc/systemd/system/{self.service_name}.service")
            model_match = re.search(r'Environment="MODEL=(.*?)"', service_file)
            current_model = model_match.group(1).split("/")[-1] if model_match else "Unknown"
        except Exception:
            current_model = "Unknown"

        return {
            "active": is_active,
            "model": current_model,
            "raw_status": status_text
        }

    async def list_models(self) -> List[str]:
        """List available .gguf models on the remote host."""
        try:
            files = await self._run_ssh_command(f"ls {self.model_path}")
            models = [f for f in files.splitlines() if f.endswith(".gguf")]
            return models
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []

    async def load_model(self, model_filename: str) -> str:
        """Load a specific model by updating the systemd service and restarting."""
        # First check if the model exists
        available_models = await self.list_models()
        if model_filename not in available_models:
            raise ValueError(f"Model {model_filename} not found on remote host")

        full_model_path = f"{self.model_path.rstrip('/')}/{model_filename}"
        
        # Update the service file using sed
        # We look for Environment="MODEL=..." and replace it
        update_cmd = f"sed -i 's|Environment=\"MODEL=.*\"|Environment=\"MODEL={full_model_path}\"|' /etc/systemd/system/{self.service_name}.service"
        await self._run_ssh_command(update_cmd)
        
        # Reload systemd and restart service
        await self._run_ssh_command("systemctl daemon-reload")
        return await self.restart()

llm_service = LLMService()
