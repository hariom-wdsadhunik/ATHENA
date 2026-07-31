"""Structured JSON logging infrastructure for ATHENA v2.

Provides contextual logger bindings and structured formatting without raw print calls.
"""

import logging
import sys
from typing import Any

import structlog


def configure_logging(level: str = "INFO", json_format: bool = True) -> None:
    """Configure structlog and standard logging for ATHENA v2.

    Args:
        level: Log level ("DEBUG", "INFO", "WARNING", "ERROR").
        json_format: If True, output structured JSON. If False, output console text.
    """

    log_level = getattr(logging, level.upper(), logging.INFO)

    processors: list[Any] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if json_format:
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Obtain a structured logger bound with a specific module name.

    Args:
        name: Name of module obtaining the logger.

    Returns:
        Bound structured logger instance.
    """
    return structlog.get_logger(name)
