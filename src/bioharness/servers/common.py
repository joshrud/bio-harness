from __future__ import annotations

import json
import os
from functools import cached_property
from pathlib import Path
from typing import Any

from ..config import HarnessConfig, load_config
from ..provenance.store import ProvenanceStore


class App:
    """Lazily loaded project state shared by a server's tools."""

    def __init__(self, config_path: str | Path | None = None):
        self.config_path = config_path or os.environ.get("BIOHARNESS_CONFIG")

    @cached_property
    def config(self) -> HarnessConfig:
        return load_config(self.config_path)

    @cached_property
    def engine(self):
        from ..data.engine import DataEngine

        return DataEngine(self.config)

    @cached_property
    def store(self) -> ProvenanceStore:
        return ProvenanceStore(self.config.runs_dir)


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, default=str)


def error_text(e: Exception) -> str:
    return f"Error: {e}"
