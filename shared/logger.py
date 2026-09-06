"""
Centralized logging configuration for SocialPulse Analytics using Loguru.
"""

import os
import sys
from pathlib import Path
from typing import Any
from loguru import logger
from dotenv import load_dotenv

# Ensure environment variables are loaded
load_dotenv()

# App environment configuration
APP_ENV: str = os.getenv("APP_ENV", "development").lower()
LOG_LEVEL: str = "DEBUG" if APP_ENV == "development" else "INFO"

# Ensure logs directory exists relative to project root or working directory
LOGS_DIR: Path = Path(os.getenv("LOGS_DIR", "logs"))
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Remove default loguru handler
logger.remove()

# 1. Standard Output Handler (Console)
CONSOLE_FORMAT: str = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)

logger.add(
    sys.stdout,
    format=CONSOLE_FORMAT,
    level=LOG_LEVEL,
    colorize=True,
    backtrace=True,
    diagnose=APP_ENV == "development",
)

# 2. General File Handler (Daily Rotation)
GENERAL_LOG_FILE: Path = LOGS_DIR / "socialpulse_{time:YYYY-MM-DD}.log"
logger.add(
    str(GENERAL_LOG_FILE),
    rotation="00:00",
    retention="30 days",
    compression="zip",
    level="INFO",
    serialize=False,
    encoding="utf-8",
    enqueue=True,
)

# 3. Error File Handler (Size-based Rotation)
ERROR_LOG_FILE: Path = LOGS_DIR / "errors_{time:YYYY-MM-DD}.log"
logger.add(
    str(ERROR_LOG_FILE),
    rotation="100 MB",
    level="ERROR",
    serialize=False,
    encoding="utf-8",
    backtrace=True,
    diagnose=True,
    enqueue=True,
)


def get_logger(name: str) -> Any:
    """
    Return a contextualized logger instance bound with the service or module name.

    Args:
        name: Logical name of the service, component, or module.

    Returns:
        A Loguru logger instance bound with {'service': name}.
    """
    return logger.bind(service=name)


__all__ = ["logger", "get_logger"]
