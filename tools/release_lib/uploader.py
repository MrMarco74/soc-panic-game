"""
Upload System for SOC-PANIC Digital
"""

import subprocess
from pathlib import Path
from typing import Dict, Any


class Uploader:
    """Handles uploading release packages to servers"""

    def __init__(self, config: Dict[str, Any], project_root: str):
        self.config = config
        self.project_root = Path(project_root)

    def upload_release(self, target: str, file_path: str, dry_run: bool = False) -> bool:
        """
        Upload release package to the specified target.
        """
        if target not in self.config:
            print(f"❌ Target '{target}' not found in configuration.")
            return False

        target_cfg = self.config[target]
        host = target_cfg.get('host')
        user = target_cfg.get('user')
        path = target_cfg.get('path')

        print(f"\n📤 Uploading {file_path} to {target.upper()}...")
        
        scp_cmd = ["scp", file_path, f"{user}@{host}:{path}/"]

        if dry_run:
            print(f"  [DRY RUN] Would execute: {' '.join(scp_cmd)}")
            return True

        try:
            subprocess.run(scp_cmd, check=True)
            print(f"  ✅ Upload successful")
            return True
        except subprocess.CalledProcessError as e:
            print(f"  ❌ Upload failed: {e}")
            return False
