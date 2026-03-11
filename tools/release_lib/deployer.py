"""
Deployment Engine for SOC-PANIC Digital
"""

import os
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, Callable, Optional


class Deployer:
    """Handles deployment to dev, prod and local environments"""
    DEFAULT_COMPOSE = "docker-compose.yml"

    def __init__(self, project_root: str, config: Optional[Dict[str, Any]] = None):
        self.project_root = Path(project_root)
        self.config = config or {}
        # Default prod config if none provided (matching manual_deploy.sh)
        if 'prod' not in self.config:
            self.config['prod'] = {
                'host': 'prod.example.org',
                'user': 'root',
                'path': '~/deploy/soc-panic',
                'docker_compose': self.DEFAULT_COMPOSE
            }

    def _run_cmd(self, cmd: list, cwd: Optional[Path] = None, log_callback: Optional[Callable[[str], None]] = None) -> bool:
        """Run a command and send output to callback"""
        if log_callback:
            log_callback(f"Executing: {' '.join(str(c) for c in cmd)}")
        
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                cwd=str(cwd) if cwd else str(self.project_root)
            )
            
            if process.stdout:
                for line in process.stdout:
                    if log_callback:
                        log_callback(line.strip())
            
            process.wait()
            return process.returncode == 0
        except Exception as e:
            if log_callback:
                log_callback(f"Error: {str(e)}")
            return False

    def _build_images(self, compose_file: str, log_callback: Optional[Callable[[str], None]]) -> bool:
        if log_callback: log_callback(">> Building Docker images locally...")
        return self._run_cmd(["docker", "compose", "-f", compose_file, "build"], log_callback=log_callback)

    def _transfer_images(self, remote_host: str, remote_path: str, compose_file: str, image_archive: str, backend_image: str, nginx_image: str, log_callback: Optional[Callable[[str], None]]) -> bool:
        if log_callback: log_callback(f">> Compressing images to {image_archive}...")
        save_cmd = f"docker save {backend_image} {nginx_image} | gzip > {image_archive}"
        if not self._run_cmd(["bash", "-c", save_cmd], log_callback=log_callback): return False

        if log_callback: log_callback(">> Transferring to remote...")
        steps = [
            (["ssh", remote_host, f"mkdir -p {remote_path}"], "Creating remote dir"),
            (["scp", image_archive, f"{remote_host}:{remote_path}/"], "Uploading archive"),
            (["ssh", remote_host, f"gunzip -c {remote_path}/{image_archive} | docker load"], "Loading images on remote"),
            (["rm", "-f", image_archive], "Cleaning up local archive"),
            (["scp", compose_file, f"{remote_host}:{remote_path}/"], "Uploading config"),
        ]
        for cmd, msg in steps:
            if log_callback: log_callback(f"   {msg}...")
            if not self._run_cmd(cmd, log_callback=log_callback): return False
        return True

    def _transfer_data(self, remote_host: str, remote_path: str, log_callback: Optional[Callable[[str], None]]) -> bool:
        if log_callback: log_callback(">> Transferring seed data and mockups...")
        data_steps = [
            (f"ssh {remote_host} 'mkdir -p {remote_path}/Scripts/soc-panic-script/data'", "Remote data dirs"),
            (f"scp Scripts/soc-panic-script/data/*.json {remote_host}:{remote_path}/Scripts/soc-panic-script/data/", "Json data"),
            (f"scp Scripts/soc-panic-script/cyrem_trainings.json {remote_host}:{remote_path}/Scripts/soc-panic-script/", "Trainings data"),
            (f"ssh {remote_host} 'mkdir -p {remote_path}/mockups'", "Mockup dir"),
            (f"rsync -az --delete mockups/ {remote_host}:{remote_path}/mockups/", "Mockups sync"),
        ]
        if os.path.exists(self.project_root / ".env"):
            data_steps.append((f"scp .env {remote_host}:{remote_path}/", "Env file"))

        for cmd_str, msg in data_steps:
            if log_callback: log_callback(f"   {msg}...")
            if not self._run_cmd(["bash", "-c", cmd_str], log_callback=log_callback): return False
        return True

    def _execute_remote(self, remote_host: str, remote_path: str, compose_file: str, log_callback: Optional[Callable[[str], None]]) -> bool:
        if log_callback: log_callback(">> Executing remote containers...")
        deploy_cmd = (
            f"ssh {remote_host} 'cd {remote_path} && "
            f"docker compose -f {compose_file} up -d --wait --remove-orphans && "
            f"docker compose -f {compose_file} restart nginx backend'"
        )
        return self._run_cmd(["bash", "-c", deploy_cmd], log_callback=log_callback)

    def deploy_remote(self, target: str = 'prod', dry_run: bool = False, log_callback: Optional[Callable[[str], None]] = None) -> bool:
        """
        Deploy to remote production (wrapping manual_deploy.sh logic).
        """
        if target not in self.config:
            if log_callback: log_callback(f"❌ Target '{target}' not found.")
            return False

        cfg = self.config[target]
        host = cfg.get('host')
        user = cfg.get('user')
        remote_path = cfg.get('path')
        compose_file = self.DEFAULT_COMPOSE
        remote_host = f"{user}@{host}"
        
        backend_image = "soc-panic_digital-backend:latest"
        nginx_image = "soc-panic_digital-nginx:latest"
        image_archive = "soc-panic_deploy.tgz"

        if log_callback: log_callback(f"🚀 Deploying to {target.upper()} ({host})...")

        if dry_run:
            if log_callback: log_callback("🔍 Dry run enabled. No changes will be made.")
            # We could simulate here, but let's keep it simple
            return True

        if not self._build_images(compose_file, log_callback): return False
        if not self._transfer_images(remote_host, remote_path, compose_file, image_archive, backend_image, nginx_image, log_callback): return False
        if not self._transfer_data(remote_host, remote_path, log_callback): return False
        if not self._execute_remote(remote_host, remote_path, compose_file, log_callback): return False

        return True

    def deploy_local(self, dry_run: bool = False, log_callback: Optional[Callable[[str], None]] = None) -> bool:
        """
        Start a local instance for development/testing.
        """
        compose_file = self.DEFAULT_COMPOSE
        if log_callback: log_callback("🏠 Starting Local Instance...")

        # Build
        if log_callback: log_callback(">> Building local images...")
        if dry_run:
            if log_callback: log_callback(f"[DRY] docker compose -f {compose_file} build")
        else:
            if not self._run_cmd(["docker", "compose", "-f", compose_file, "build"], log_callback=log_callback):
                return False

        # Up
        if log_callback: log_callback(">> Starting containers...")
        if dry_run:
            if log_callback: log_callback(f"[DRY] docker compose -f {compose_file} up -d")
        else:
            if not self._run_cmd(["docker", "compose", "-f", compose_file, "up", "-d"], log_callback=log_callback):
                return False

        if log_callback: log_callback("\n✅ Local Instance is running!")
        return True

    def stop_local(self, dry_run: bool = False, log_callback: Optional[Callable[[str], None]] = None) -> bool:
        """
        Stop the local development instance.
        """
        compose_file = self.DEFAULT_COMPOSE
        if log_callback: log_callback("🛑 Stopping Local Instance...")

        if dry_run:
            if log_callback: log_callback(f"[DRY] docker compose -f {compose_file} down")
        else:
            if not self._run_cmd(["docker", "compose", "-f", compose_file, "down"], log_callback=log_callback):
                return False

        if log_callback: log_callback("\n✅ Local Instance stopped.")
        return True

    def stream_logs(self, target: str = 'local', log_callback: Optional[Callable[[str], None]] = None) -> Optional[subprocess.Popen]:
        """
        Stream logs from the specified target ('local' or 'prod').
        Returns the process object so the caller can terminate it.
        """
        compose_file = self.DEFAULT_COMPOSE
        
        if target == 'local':
            cmd = ["docker", "compose", "-f", compose_file, "logs", "-f", "--tail", "100"]
            cwd = self.project_root
        else:
            if target not in self.config:
                if log_callback: log_callback(f"❌ Target '{target}' not found.")
                return None
            
            cfg = self.config[target]
            host = cfg.get('host')
            user = cfg.get('user')
            remote_path = cfg.get('path')
            remote_compose = cfg.get('docker_compose', 'docker-compose.yml')
            
            remote_cmd = f"cd {remote_path} && docker compose -f {remote_compose} logs -f --tail 100"
            cmd = ["ssh", f"{user}@{host}", remote_cmd]
            cwd = self.project_root

        if log_callback:
            log_callback(f"📡 Starting log stream for {target.upper()}...")
        
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                cwd=str(cwd)
            )
            return process
        except Exception as e:
            if log_callback:
                log_callback(f"Error starting log stream: {str(e)}")
            return None

    def _run_ssh_sync(self, cmd: str, target: str = "root@gpuhost") -> tuple[bool, str]:
        """Run a synchronous SSH command."""
        try:
            result = subprocess.run(
                ["ssh", target, cmd],
                capture_output=True,
                text=True,
                check=False
            )
            return result.returncode == 0, result.stdout.strip() + result.stderr.strip()
        except Exception as e:
            return False, str(e)

    def get_llm_status(self) -> Dict[str, Any]:
        """Get the status of the llama-server service."""
        success, status_text = self._run_ssh_sync("systemctl status llama-server --no-pager")
        is_active = success and "Active: active (running)" in status_text

        # Get loaded model
        success_cat, service_file = self._run_ssh_sync("cat /etc/systemd/system/llama-server.service")
        current_model = "Unknown"
        import re
        if success_cat:
            model_match = re.search(r'Environment="MODEL=(.*?)"', service_file)
            if model_match:
                current_model = model_match.group(1).split("/")[-1]

        return {
            "active": is_active,
            "model": current_model,
            "raw_status": status_text
        }

    def start_llm(self) -> bool:
        """Start the llama-server service."""
        success, _ = self._run_ssh_sync("systemctl start llama-server")
        return success

    def stop_llm(self) -> bool:
        """Stop the llama-server service."""
        success, _ = self._run_ssh_sync("systemctl stop llama-server")
        return success

    def list_llm_models(self) -> list[str]:
        """List available .gguf models on the remote host."""
        success, output = self._run_ssh_sync("ls /models/")
        if success:
            return [f for f in output.splitlines() if f.endswith(".gguf")]
        return []

    def load_llm_model(self, model_filename: str) -> bool:
        """Load a specific model by updating the systemd service and restarting."""
        full_model_path = f"/models/{model_filename}"
        update_cmd = f"sed -i 's|--model .*|--model {full_model_path} --host 0.0.0.0 --port 11434 --n_gpu_layers 30|' /etc/systemd/system/llama-server.service"
        if not self._run_ssh_sync(update_cmd)[0]:
            return False
        if not self._run_ssh_sync("systemctl daemon-reload")[0]:
            return False
        return self._run_ssh_sync("systemctl restart llama-server")[0]

    def get_remote_telemetry(self, target: str = "root@gpuhost") -> Dict[str, Any]:
        """Collect CPU, GPU, RAM, VRAM stats from remote host."""
        cmd = (
            "nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader,nounits "
            "&& grep 'cpu ' /proc/stat "
            "&& free -b | grep Mem"
        )
        success, output = self._run_ssh_sync(cmd, target)
        if not success:
            return {}

        try:
            lines = output.strip().splitlines()
            if len(lines) < 3:
                return {}

            # Parse GPU (nvidia-smi)
            gpu_parts = [p.strip() for p in lines[0].split(",")]
            vram_used = int(gpu_parts[0])
            vram_total = int(gpu_parts[1])
            gpu_util = int(gpu_parts[2])

            # Parse CPU (/proc/stat)
            cpu_fields = lines[1].split()
            # user nice system idle iowait irq softirq steal
            jiffies = [int(x) for x in cpu_fields[1:8]]
            total_j = sum(jiffies)
            idle_j = jiffies[3]

            # Parse RAM (free -b)
            mem_parts = lines[2].split()
            ram_total = int(mem_parts[1])
            ram_used = int(mem_parts[2])

            return {
                "gpu": gpu_util,
                "vram_used": vram_used,
                "vram_total": vram_total,
                "cpu_total_j": total_j,
                "cpu_idle_j": idle_j,
                "ram_used": ram_used,
                "ram_total": ram_total,
                "timestamp": time.time()
            }
        except Exception:
            return {}
