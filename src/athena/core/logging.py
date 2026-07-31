"""Structured logging engine for ATHENA v2 based on structlog."""

import logging
import sys
from typing import Any, cast

import structlog
from structlog.stdlib import BoundLogger


def configure_logging(level: str = "INFO") -> None:
    """Configure structlog JSON structured logging handlers and processors.

    Args:
        level: Log level string ("DEBUG", "INFO", "WARNING", "ERROR").
    """

    log_level = getattr(logging, level.upper(), logging.INFO)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(sys.stderr),
        cache_logger_on_first_use=True,
    )


def get_logger(module_name: str, **default_context: Any) -> BoundLogger:
    """Retrieve a bound structured logger instance for a given module.

    Args:
        module_name: Name of the calling module or component.
        **default_context: Key-value context pairs to bind to all log statements.

    Returns:
        BoundLogger instance with attached module metadata.
    """

    logger = structlog.get_logger(module=module_name, **default_context)
    return cast(BoundLogger, logger)
