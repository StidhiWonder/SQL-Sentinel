import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


def resource_path(relative: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / relative


def data_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_STATE_HOME")
                or (Path.home() / ".local" / "state"))
    return base / "SQLSentinel"


def setup_logging() -> None:
    folder = data_path()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / "sentinel.log", maxBytes=1_000_000,
                                  backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(name)s %(message)s", force=True)
