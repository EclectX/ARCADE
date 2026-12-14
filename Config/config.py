import pathlib
import json
import logging as log
import copy
from datetime import datetime

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent

DEFAULT_CONFIG_PATH = BASE_DIR / "Config" / "default_config.json"
# Every run will have its own output directory with a timestamp to avoid overwriting previous results
OUTPUT_DIR = BASE_DIR / "output" / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


with open(DEFAULT_CONFIG_PATH, "r") as f:
    DEFAULT_CONFIG = json.load(f)


def _update_config_recursive(default: dict, update: dict) -> None:
    for key, value in update.items():
        if isinstance(value, dict) and key in default:
            _update_config_recursive(default[key], value)
        else:
            default[key] = value


def get_config(sim_config_path=DEFAULT_CONFIG_PATH) -> dict:
    config = copy.deepcopy(DEFAULT_CONFIG)

    # Load the simulation config and update the default config recursively
    with open(sim_config_path, "r") as f:
        sim_config = json.load(f)

    _update_config_recursive(config, sim_config)

    # Get loglevel configuration
    loglevel = getattr(log, config["DEBUG"]["LOGLEVEL"].upper(), log.CRITICAL)
    log.basicConfig(level=loglevel)

    return config