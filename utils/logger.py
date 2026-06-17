"""Small shared logger. Logs each request/turn/DB check to console + file."""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "reports"
LOG_DIR.mkdir(exist_ok=True)

_configured = False


def _configure() -> None:
    global _configured
    if _configured:
        return
    fmt = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_DIR / "run.log", encoding="utf-8"),
        ],
    )
    _configured = True


def get_logger(name: str) -> logging.Logger:
    _configure()
    return logging.getLogger(name)
