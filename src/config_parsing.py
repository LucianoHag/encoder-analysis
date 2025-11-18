from pathlib import Path
from toml import load
from typing import Any


class TomlConfig:

    toml_config: dict[str, Any] = {}

    @classmethod
    def load_config(cls, toml_path: Path):
        config = load(toml_path)
        cls.toml_config = config

        # global toml_config
        # print(f"global config: {toml_config}")
        # toml_config = config
        # print(f"global config: {toml_config}")
        # for key, val in config.items():
        #     toml_config[key] = val

        return config

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> bool:
        """
        TODO #1: Make sure the config is valid & contains at least the parameters we need.

        This is the first step into converting the TOML config into a Python class, for later use.
        """
        return False
