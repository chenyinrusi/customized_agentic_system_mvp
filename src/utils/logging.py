"""Centralised logging setup using loguru."""
import sys
from pathlib import Path
from loguru import logger as loguru_logger


def setup_logging(level: str = "INFO", log_file: str = "logs/agent.log") -> None:
    loguru_logger.remove()
    loguru_logger.add(
        sys.stderr,
        level=level.upper(),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan> | <level>{message}</level>",  # noqa: E501
        colorize=True,
    )
    log_path = Path(log_file)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        loguru_logger.add(
            log_path,
            level="DEBUG",
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
            rotation="10 MB",
            retention="7 days",
        )
    except Exception as exc:
        loguru_logger.warning(f"File logging unavailable at {log_file}: {exc}")


def get_logger(name: str):
    return loguru_logger.bind(name=name)
