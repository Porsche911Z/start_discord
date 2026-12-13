import json
import os
import sys
from typing import Any

APP_DATA_DIR = os.path.join(os.path.expandvars(r"%LOCALAPPDATA%"), "ZapretDiscordLauncher")
os.makedirs(APP_DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(APP_DATA_DIR, "config.json")
RUNNER_BAT = os.path.join(APP_DATA_DIR, "run_selected.bat")
TASK_NAME = "ZapretBypass"
DISCORD_UPDATER = os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")


def resource_path(relative_path: str) -> str:
    if hasattr(sys, "_MEIPASS"):
        base_path = getattr(sys, "_MEIPASS")  # noqa: B009
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def load_app_config() -> dict[str, Any]:
    if not os.path.exists(CONFIG_FILE):
        return {}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def save_app_config(data: dict[str, Any]) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
    except Exception:  # noqa: BLE001, S110
        pass