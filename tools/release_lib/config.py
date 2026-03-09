"""
Configuration Management for SOC-PANIC Digital
"""

import os
import re
import yaml
from pathlib import Path
from typing import Dict, Any, Optional


class ReleaseConfig:
    """Manage release automation configuration"""

    DEFAULT_CONFIG_PATH = Path.home() / ".soc-panic" / "release.yaml"

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path) if config_path else self.DEFAULT_CONFIG_PATH
        self.config: Dict[str, Any] = {}

        if self.config_path.exists():
            self.load()

    def load(self) -> None:
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {self.config_path}. "
                f"Run 'release.py init-config' to create a template."
            )

        with open(self.config_path, 'r') as f:
            raw_config = yaml.safe_load(f)

        self.config = self._expand_env_vars(raw_config)

    def _expand_env_vars(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: self._expand_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._expand_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            def replace_env_var(match):
                var_name = match.group(1)
                value = os.getenv(var_name)
                return value if value is not None else f"${{{var_name}}}"
            return re.sub(r'\$\{([^}]+)\}', replace_env_var, obj)
        return obj

    def get(self, key_path: str, default: Any = None) -> Any:
        keys = key_path.split('.')
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def validate(self) -> bool:
        # Simplified validation for dev/prod focus
        required_sections = ['deploy']
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Missing required section: '{section}'")
        
        deploy_cfg = self.config.get('deploy', {})
        if 'dev' not in deploy_cfg or 'prod' not in deploy_cfg:
            raise ValueError("Deploy section must contain both 'dev' and 'prod' configurations.")

        return True

    @staticmethod
    def create_template(output_path: Optional[str] = None) -> Path:
        template_path = Path(output_path) if output_path else ReleaseConfig.DEFAULT_CONFIG_PATH
        template_path.parent.mkdir(parents=True, exist_ok=True)

        template_content = """# SOC-PANIC Digital Release Configuration

# Deployment settings
deploy:
  dev:
    host: dev.soc-panic.de
    user: mrmarco
    path: /path/to/dev/deployment
    docker_compose: docker-compose.dev.yml
  
  prod:
    host: digital.soc-panic.de
    user: mrmarco
    path: /path/to/prod/deployment
    docker_compose: docker-compose.yml

# Translation settings (requires GEMINI_API_KEY environment variable)
translation:
  service: gemini
  api_key: ${GEMINI_API_KEY}
  model: gemini-2.0-flash

# Git settings
git:
  auto_commit: true
  auto_tag: true
"""
        with open(template_path, 'w') as f:
            f.write(template_content)
        template_path.chmod(0o600)
        return template_path
