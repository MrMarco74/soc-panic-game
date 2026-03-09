"""
File Update Engine for SOC-PANIC Digital
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any


class FileUpdater:
    """Handle automatic updates of project files during release"""

    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.backups: List[Path] = []

    def update_all_files(
        self,
        version: str,
        dry_run: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Update all registered files with the new version.
        """
        results = []
        
        # Target 1: game-backend/app/main.py
        results.append(self._update_main_py(version, dry_run))
        
        return results

    def _update_main_py(self, version: str, dry_run: bool) -> Dict[str, Any]:
        file_path = self.project_root / "game-backend" / "app" / "main.py"
        if not file_path.exists():
            return {"file": str(file_path), "changed": False, "matches": 0, "error": "File not found"}

        with open(file_path, 'r') as f:
            content = f.read()

        # Update version="X.Y.Z"
        new_content, count = re.subn(
            r'(version\s*=\s*["\'])(\d+\.\d+\.\d+)(["\'])',
            f'\\1{version}\\3',
            content
        )

        if count > 0 and not dry_run:
            self._create_backup(file_path)
            with open(file_path, 'w') as f:
                f.write(new_content)

        return {"file": "game-backend/app/main.py", "changed": count > 0, "matches": count}

    def _create_backup(self, file_path: Path):
        backup_path = file_path.with_suffix(file_path.suffix + ".bak")
        with open(file_path, 'r') as src, open(backup_path, 'w') as dst:
            dst.write(src.read())
        self.backups.append(backup_path)

    def rollback(self):
        """Restore all backups and remove them"""
        for backup_path in self.backups:
            original_path = backup_path.with_suffix('')
            if backup_path.exists():
                with open(backup_path, 'r') as src, open(original_path, 'w') as dst:
                    dst.write(src.read())
                backup_path.unlink()
        self.backups = []

    def cleanup_backups(self):
        """Remove all backup files"""
        for backup_path in self.backups:
            if backup_path.exists():
                backup_path.unlink()
        self.backups = []
