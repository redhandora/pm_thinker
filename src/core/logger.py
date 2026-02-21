"""Logging configuration module."""
from loguru import logger
import sys
from pathlib import Path


def setup_logger(log_dir: str = "logs"):
    """Setup logging configuration.

    Args:
        log_dir: Directory to store log files
    """
    # Create log directory
    Path(log_dir).mkdir(exist_ok=True)

    # Remove default handler
    logger.remove()

    # Console handler with color
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level="INFO",
        colorize=True
    )

    # Trade log
    logger.add(
        f"{log_dir}/trades.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
        level="INFO",
        rotation="1 day",
        retention="30 days",
        filter=lambda record: "TRADE" in record["extra"]
    )

    # Signal log
    logger.add(
        f"{log_dir}/signals.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
        level="INFO",
        rotation="1 day",
        retention="30 days",
        filter=lambda record: "SIGNAL" in record["extra"]
    )

    # Error log
    logger.add(
        f"{log_dir}/errors.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} - {message}",
        level="ERROR",
        rotation="1 day",
        retention="30 days"
    )

    # Performance log
    logger.add(
        f"{log_dir}/performance.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        level="INFO",
        rotation="1 day",
        retention="7 days",
        filter=lambda record: "PERF" in record["extra"]
    )

    return logger


def log_trade(message: str):
    """Log trade event."""
    logger.bind(TRADE=True).info(message)


def log_signal(message: str):
    """Log signal event."""
    logger.bind(SIGNAL=True).info(message)


def log_performance(message: str):
    """Log performance metric."""
    logger.bind(PERF=True).info(message)
