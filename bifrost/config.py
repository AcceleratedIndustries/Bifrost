"""
Configuration file handling for Bifrost
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional


class BifrostConfig:
    """Handles loading and managing Bifrost configuration"""

    DEFAULT_CONFIG_DIR = Path.home() / ".config" / "bifrost"
    DEFAULT_CONFIG_FILE = DEFAULT_CONFIG_DIR / "config.json"

    DEFAULT_CONFIG = {
        "signal": {
            "phone_number": "",
            "recipient": "",
            "cli_path": "/usr/bin/signal-cli"
        },
        "terminal": {
            "tool": "ydotool"
        },
        "daemon": {
            "poll_interval": 2,
            "request_timeout": 300,
            "log_file": str(DEFAULT_CONFIG_DIR / "bifrost.log"),
            "pid_file": str(DEFAULT_CONFIG_DIR / "bifrost.pid")
        },
        "state": {
            "db_path": str(DEFAULT_CONFIG_DIR / "state.json")
        }
    }

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize configuration

        Args:
            config_path: Optional custom config file path
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_FILE
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create default"""
        if not self.config_path.exists():
            return self.DEFAULT_CONFIG.copy()

        try:
            with open(self.config_path, 'r') as f:
                loaded_config = json.load(f)

            # Merge with defaults to ensure all keys exist
            config = self.DEFAULT_CONFIG.copy()
            self._deep_merge(config, loaded_config)
            return config
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading config from {self.config_path}: {e}")
            print("Using default configuration")
            return self.DEFAULT_CONFIG.copy()

    def _deep_merge(self, base: Dict, overlay: Dict) -> None:
        """Recursively merge overlay dict into base dict"""
        for key, value in overlay.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def save(self) -> None:
        """Save current configuration to file"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.config_path, 'w') as f:
            json.dump(self.config, f, indent=2)

        print(f"Configuration saved to {self.config_path}")

    def get(self, *keys: str, default: Any = None) -> Any:
        """
        Get a configuration value using dot notation

        Args:
            *keys: Sequence of keys to traverse (e.g., 'signal', 'phone_number')
            default: Default value if key not found

        Returns:
            Configuration value or default
        """
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def set(self, *keys: str, value: Any) -> None:
        """
        Set a configuration value using dot notation

        Args:
            *keys: Sequence of keys to traverse (e.g., 'signal', 'phone_number')
            value: Value to set
        """
        config = self.config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        config[keys[-1]] = value

    def ensure_directories(self) -> None:
        """Ensure all necessary directories exist"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure state DB directory exists
        state_db_path = Path(self.get("state", "db_path"))
        state_db_path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure log file directory exists
        log_file_path = Path(self.get("daemon", "log_file"))
        log_file_path.parent.mkdir(parents=True, exist_ok=True)

    def validate(self) -> tuple[bool, list[str]]:
        """
        Validate configuration

        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []

        # Check required signal config
        if not self.get("signal", "phone_number"):
            errors.append("Signal phone_number is not configured")

        if not self.get("signal", "recipient"):
            errors.append("Signal recipient is not configured")

        # Check if signal-cli exists
        signal_cli_path = self.get("signal", "cli_path")
        if not Path(signal_cli_path).exists():
            errors.append(f"signal-cli not found at {signal_cli_path}")

        # Check if ydotool is available
        terminal_tool = self.get("terminal", "tool")
        if terminal_tool == "ydotool":
            import shutil
            if not shutil.which("ydotool"):
                errors.append("ydotool not found in PATH")

        return (len(errors) == 0, errors)

    def __repr__(self) -> str:
        return f"BifrostConfig(path={self.config_path})"


def create_example_config(output_path: Optional[Path] = None) -> None:
    """
    Create an example configuration file

    Args:
        output_path: Where to write the example config
    """
    if output_path is None:
        output_path = Path("config") / "config.example.json"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    example = BifrostConfig.DEFAULT_CONFIG.copy()
    example["signal"]["phone_number"] = "+1234567890"
    example["signal"]["recipient"] = "+1234567890"

    with open(output_path, 'w') as f:
        json.dump(example, f, indent=2)

    print(f"Example configuration created at {output_path}")
