'''
Created on Dec 13, 2026

@author: jgnoss
'''
'''
settings_manager.py
Auto-sustaining YAML configuration manager with cross-platform paths & dev/prod/test profiles
'''
import copy
import os
from pathlib import Path
import sys
import yaml
from eds_studio.config.config import APP_NAME
from eds_studio.core.product_catalog import DEFAULT_TABLE_NAME

def get_app_config_dir() -> Path:
    """Resolve the OS-native per-user configuration directory (Linux, macOS, Windows)."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP_NAME

CONFIG_DIR = str(get_app_config_dir())
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.yaml")
DEFAULT_PLUGINS_DIR = os.path.join(CONFIG_DIR, "plugins")

def _make_profile_defaults(db_filename: str, channel: str) -> dict:
    return {
        "catalog": {
            "db_path": os.path.join(CONFIG_DIR, db_filename),
            "table_name": DEFAULT_TABLE_NAME,
        },
        "can_network": {
            "interface": "socketcan",
            "channel": channel,
            "bitrate": 500000,
        },
        "paths": {
            "last_eds_dir": str(Path.home()),
            "last_export_dir": str(Path.home()),
            "user_plugins_dir": DEFAULT_PLUGINS_DIR,
        },
        "tools": {
            "dcf2c_path": "",
            "dcfgen_path": "",
        },
    }

DEFAULT_SETTINGS = {
    "dev": _make_profile_defaults("catalog_dev.db", "vcan0"),
    "prod": _make_profile_defaults("catalog.db", "can0"),
    "test": _make_profile_defaults("catalog_test.db", "vcan0"),
}

def _deep_merge_defaults(base: dict, override: dict) -> bool:
    """Recursively merge user values into defaults; returns True if new keys were backfilled."""
    dirty = False
    for key, val in base.items():
        if key not in override:
            dirty = True
        elif isinstance(val, dict) and isinstance(override[key], dict):
            if _deep_merge_defaults(val, override[key]):
                dirty = True
        else:
            base[key] = override[key]
    return dirty

def save_system_config(settings: dict) -> None:
    """Persist full settings dictionary cleanly to config.yaml."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            yaml.safe_dump(settings, f, sort_keys=False)
    except Exception as e:
        print(f"[SETTINGS] Failed to save {CONFIG_FILE}: {e}")

def load_system_config() -> dict:
    """
    Reads config.yaml from the OS-native config folder.
    Auto-generates or backfills missing dev/prod/test settings and user plugin directories.
    """
    os.makedirs(CONFIG_DIR, exist_ok=True)
    os.makedirs(os.path.join(DEFAULT_PLUGINS_DIR, "templates"), exist_ok=True)
    os.makedirs(os.path.join(DEFAULT_PLUGINS_DIR, "exporters"), exist_ok=True)
    os.makedirs(os.path.join(DEFAULT_PLUGINS_DIR, "blocks"), exist_ok=True)
    
    
    settings = copy.deepcopy(DEFAULT_SETTINGS)

    if not os.path.exists(CONFIG_FILE):
        save_system_config(settings)
        print(f"[SETTINGS] Generated baseline configuration at: {CONFIG_FILE}")
        return settings

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            user_config = yaml.safe_load(f) or {}
        if _deep_merge_defaults(settings, user_config):
            save_system_config(settings)
        return settings
    except Exception as e:
        print(f"[SETTINGS] Error parsing config.yaml, reverting to defaults: {e}")
        return settings


