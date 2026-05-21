import logging
import os

# -------------------------------------------------------
# Centralized Logger
# -------------------------------------------------------

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)

def get_logger(name: str) -> logging.Logger:
    """
    Call this at the top of any file to get a logger.
    Usage:  logger = get_logger(__name__)
    Then:   logger.info("something happened")
            logger.warning("something weird")
            logger.error("something broke")
    """
    return logging.getLogger(name)