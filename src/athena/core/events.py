"""Event bus and event dispatching infrastructure for ATHENA v2.

Enables loose coupling and audit logging across research pipeline milestones.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class Event:
    """Base immutable event object payload."""

    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class EventBus:
    """Synchronous in-memory event bus for subscribing to and dispatching pipeline events."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[Event], None]]] = {}

    def subscribe(self, topic: str, handler: Callable[[Event], None]) -> None:
        """Subscribe a handler callback to a specific event topic.

        Args:
            topic: Topic string (e.g., "pipeline.started", "data.ingested").
            handler: Callable taking an Event payload.
        """
        if topic not in self._subscribers:
            self._subscribers[topic] = []
        self._subscribers[topic].append(handler)

    def publish(self, event: Event) -> None:
        """Publish an event payload to all topic subscribers.

        Args:
            event: Immutable Event object.
        """
        if event.topic in self._subscribers:
            for handler in self._subscribers[event.topic]:
                handler(event)

    def clear(self) -> None:
        """Clear all registered event subscribers (for testing)."""
        self._subscribers.clear()


default_event_bus = EventBus()
