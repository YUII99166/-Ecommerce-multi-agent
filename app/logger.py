"""logger — 结构化日志配置

用法:
    from app.logger import log
    log.info("chat response  user=%s  intent=%s", user_id, intent)
"""

import logging
import sys

from app.config import get_settings


def _setup() -> logging.Logger:
    settings = get_settings()
    logger = logging.getLogger("ecommerce_assistant")
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        fmt="%(asctime)s | %(levelname)-5s | %(message)s",
        datefmt="%H:%M:%S",
    ))
    if not logger.handlers:
        logger.addHandler(handler)

    return logger


log = _setup()
