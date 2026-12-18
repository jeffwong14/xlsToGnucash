#!/usr/bin/env python3

import re
from pathlib import Path
from typing import Any
import logging
import yaml

class ParseColumnMapping:
    def __init__(self, config_file: str | Path | None = None):
        if config_file is None:
            raise ValueError("config_file must be provided")

        with Path(config_file).open(encoding="utf-8") as file:
            rules = yaml.safe_load(file)

        if not isinstance(rules, dict):
            raise ValueError(f"Expected a mapping of rules in {config_file}")

        self.rules: dict[str, dict[str, Any]] = rules

    def get_mapping(self, filename: str | Path, sheet: str) -> dict[str, Any]:
        """Return the matching rule, including its header setting and columns."""
        basename = Path(filename).name

        for rule in self.rules.values():
            for sheet_pattern in rule["sheets"]:
                file_pattern, rule_sheet = sheet_pattern.split("|", maxsplit=1)
                if rule_sheet == sheet and re.fullmatch(file_pattern, basename):
                    """debug message"""
                    logging.debug(f"Matched rule for file {basename!r}, sheet {sheet!r}: {rule}")
                    return rule

        raise LookupError(f"No column mapping found for {basename!r}, sheet {sheet!r}")