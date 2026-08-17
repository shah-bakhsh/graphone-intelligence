"""Structured logging setup. Reads config/logging.yaml and adds a
run_id-aware adapter so every log line can carry run/source/worker context
without call sites needing to pass those fields manually every time."""
from __future__ import annotations

import logging
import logging.config
import uuid
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "logging.yaml"


def setup_logging(level: str | None = None) -> None:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            config = yaml.safe_load(fh)
        logging.config.dictConfig(config)
    else:
        logging.basicConfig(level=logging.INFO)
    if level:
        logging.getLogger("graphone").setLevel(level)


def new_run_id() -> str:
    return str(uuid.uuid4())


class RunContextAdapter(logging.LoggerAdapter):
    """Injects run_id/source/worker_id into every log record's message."""

    def process(self, msg, kwargs):
        context = " ".join(f"{k}={v}" for k, v in self.extra.items())
        return f"{msg} {context}", kwargs
