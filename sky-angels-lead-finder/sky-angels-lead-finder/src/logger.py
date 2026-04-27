"""
logger.py — Setup centralizzato del logging
"""

import logging
import sys
from src.config import LOG_LEVEL


def get_logger(name: str) -> logging.Logger:
    """Restituisce un logger configurato con formato standard."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger  # Evita duplicati

    level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
