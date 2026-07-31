"""Unit tests for ATHENA v2 extended Level 0 core infrastructure (registry, result, events, metadata, constants, interfaces, logging)."""

from datetime import datetime, timezone

import pytest

from athena.core.constants import DEFAULT_RANDOM_SEED, EPSILON
from athena.core.events import Event, EventBus
from athena.core.interfaces import ComponentInterface
from athena.core.logging import configure_logging, get_logger
from athena.core.metadata import ExecutionMetadata, compute_sha256_dict
from athena.core.registry import Registry, RegistryError
from athena.core.result import Err, Ok


class DummyComponent(ComponentInterface):
    """Concrete component for testing interfaces and registry."""

    @property
    def name(self) -> str:
        return "dummy_component"

    @property
    def version(self) -> str:
        return "1.0.0"


class TestCoreExtensions:
    """Test suite for extended Level 0 core modules."""

    def test_registry_registration_and_lookup(self) -> None:
        """Verify Registry registration, duplicate check, and lookup."""
        reg: Registry[ComponentInterface] = Registry("test_registry")

        @reg.register("dummy")
        class RegisteredDummy(DummyComponent):
            pass

        assert reg.contains("dummy") is True
        assert reg.list_registered() == ["dummy"]

        component_cls = reg.get("dummy")
        instance = component_cls()
        assert instance.name == "dummy_component"

        # Duplicate registration error
        with pytest.raises(RegistryError):

            @reg.register("dummy")
            class DuplicateDummy(DummyComponent):
                pass

        # Key not found error
        with pytest.raises(RegistryError):
            reg.get("nonexistent")

    def test_monadic_result_ok_and_err(self) -> None:
        """Verify Result monad (Ok and Err) operations."""
        ok_res = Ok(42)
        assert ok_res.is_ok() is True
        assert ok_res.is_err() is False
        assert ok_res.unwrap() == 42
        assert ok_res.unwrap_or(0) == 42

        err_res = Err("Math overflow")
        assert err_res.is_ok() is False
        assert err_res.is_err() is True
        assert err_res.error == "Math overflow"
        assert err_res.unwrap_or(0) == 0

        with pytest.raises(RuntimeError):
            err_res.unwrap()

    def test_event_bus_publish_and_subscribe(self) -> None:
        """Verify EventBus event publication and handling."""
        bus = EventBus()
        received_events: list[Event] = []

        def handler(event: Event) -> None:
            received_events.append(event)

        bus.subscribe("data.ingested", handler)

        event = Event(topic="data.ingested", payload={"symbol": "BTC-USDT", "rows": 100})
        bus.publish(event)

        assert len(received_events) == 1
        assert received_events[0].payload["symbol"] == "BTC-USDT"

    def test_metadata_and_sha256_hash(self) -> None:
        """Verify ExecutionMetadata and SHA-256 hash generation."""
        meta = ExecutionMetadata(run_id="run_001", random_seed=42)
        meta_dict = meta.to_dict()

        assert meta_dict["run_id"] == "run_001"
        assert meta_dict["random_seed"] == 42
        assert "timestamp" in meta_dict

        digest = compute_sha256_dict({"a": 1, "b": 2})
        assert len(digest) == 64

    def test_constants_and_logging_configuration(self) -> None:
        """Verify system constants and logging initialization."""
        assert EPSILON == 1e-12
        assert DEFAULT_RANDOM_SEED == 42

        configure_logging(level="DEBUG", json_format=True)
        logger = get_logger("athena.test")
        assert logger is not None
