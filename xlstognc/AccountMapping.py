#!/usr/bin/env python3

import logging
from pathlib import Path
from typing import Any

class AccountMapping:
    def __init__(self, config_file: str | Path | None = None):
        if config_file is None:
            raise ValueError("config_file must be provided")

        """Load account mappings from a Java-style properties file."""
        mapping: dict[str, str] = {}

        with Path(config_file).open(encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                line = line.strip()
                if not line or line.startswith(("#", "!")):
                    continue

                if "=" not in line:
                    raise ValueError(
                        f"Invalid property at {config_file}:{line_number}: expected key=value"
                    )

                key, value = line.split("=", maxsplit=1)
                key = key.strip()
                value = value.strip()
                if not key:
                    raise ValueError(
                        f"Invalid property at {config_file}:{line_number}: key cannot be empty"
                    )
                mapping[key] = value
        self.mapping: dict[str, str] = mapping

    def get_mapping(self) -> dict[str, Any]:
        return self.mapping

    def get(self, key: str) -> str | None:
        logging.debug(f"AccountMapping.get: key={key}, value={self.mapping.get(key)}")
        return self.mapping.get(key)
