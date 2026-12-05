
import os
import json
import sys

def load_config():
    """
    Load configuration from config/config.json (located at project root).
    Returns the config dictionary.
    """
    # Determine the project root relative to this file
    # This file is in backend/utils/config_loader.py
    # Root is ../../
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(os.path.dirname(current_dir)) # Up to root/backend? No, file is in backend/utils.
    # __file__ = backend/utils/config_loader.py
    # os.path.dirname = backend/utils
    # os.path.dirname = backend
    # os.path.dirname = RAKSHAKOSH_LOCAL (Root)
    
    root_dir = os.path.dirname(os.path.dirname(current_dir))
    config_path = os.path.join(root_dir, "config", "config.json")
    
    if not os.path.exists(config_path):
        # Fallback for when running from different contexts?
        # Try looking one level up just in case
        root_dir = os.path.dirname(current_dir) # backend
        config_path_alt = os.path.join(root_dir, "..", "config", "config.json")
        if os.path.exists(config_path_alt):
            config_path = config_path_alt
        else:
            raise FileNotFoundError(f"Config file not found at: {config_path}")

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return {}

# Singleton-like access
CONFIG = load_config()
