"""Unit tests for ATHENA v2 canonical domain models (athena.models)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from athena.core.types import ExecutionType, TimeFrame, TradeSide
from athena.models import (
    Candle,
    Dataset,
    Experiment,
    Feature,
    Hypothesis,
    Metric,
    Order,
    Position,
    Report,
    Signal,
    Trade,
    ValidationResult,
)


class TestMarketDomainModels:
    """Test suite for Candle, Dataset, Order, Trade, and Position domain models."""

    def test_candle_valid_creation_and_serialization(self) -> None:
        """Verify valid Candle instantiation and immutability."""
        now = datetime.now(UTC)
        candle = Candle(
            timestamp=now,
            symbol="BTC-USDT",
            open=100.0,
            high=105.0,
            low=98.0,
            close=102.0,
            volume=150.5,
        )
        assert candle.symbol == "BTC-USDT"
        assert candle.high == 105.0
        assert candle.to_dict()["open"] == 100.0

        # Immutability policy check (Pydantic v2 raises ValidationError for frozen instances)
        with pytest.raises(ValidationError):
            candle.open = 101.0  # type: ignore[misc]

    def test_candle_invalid_price_bounds(self) -> None:
        """Verify Candle raises ValidationError on invalid price bounds."""
        now = datetime.now(UTC)
        # high < max(open, close)
        with pytest.raises(ValidationError):
            Candle(
                timestamp=now,
                symbol="BTC-USDT",
                open=100.0,
                high=99.0,  # Invalid
                low=95.0,
                close=102.0,
                volume=10.0,
            )

        # low > min(open, close)
        with pytest.raises(ValidationError):
            Candle(
                timestamp=now,
                symbol="BTC-USDT",
                open=100.0,
                high=110.0,
                low=101.0,  # Invalid
                close=102.0,
                volume=10.0,
            )

    def test_dataset_date_bounds_validation(self) -> None:
        """Verify Dataset date range validation."""
        start = datetime(2025, 1, 1, tzinfo=UTC)
        end = datetime(2025, 12, 31, tzinfo=UTC)
        dataset = Dataset(
            dataset_id="ds_001",
            symbol="BTC-USDT",
            timeframe=TimeFrame.MINUTE_1,
            start_date=start,
            end_date=end,
            row_count=525600,
            sha256_hash="a" * 64,
        )
        assert dataset.row_count == 525600

        # Invalid range start > end
        with pytest.raises(ValidationError):
            Dataset(
                dataset_id="ds_001",
                symbol="BTC-USDT",
                timeframe=TimeFrame.MINUTE_1,
                start_date=end,
                end_date=start,  # Invalid
                row_count=10,
                sha256_hash="a" * 64,
            )

    def test_order_trade_position_models(self) -> None:
        """Verify Order, Trade, and Position model instantiation."""
        now = datetime.now(UTC)
        order = Order(
            order_id="ord_01",
            timestamp=now,
            symbol="EUR-USD",
            side=TradeSide.BUY,
            execution_type=ExecutionType.MARKET,
            quantity=1000.0,
        )
        assert order.side == TradeSide.BUY

        trade = Trade(
            trade_id="trd_01",
            order_id="ord_01",
            timestamp=now,
            symbol="EUR-USD",
            side=TradeSide.BUY,
            price=1.0850,
            quantity=1000.0,
            fee=0.10,
            slippage=0.0001,
        )
        assert trade.price == 1.0850

        position = Position(
            symbol="EUR-USD",
            quantity=1000.0,
            average_entry_price=1.0850,
            current_price=1.0900,
            unrealized_pnl=5.0,
        )
        assert position.unrealized_pnl == 5.0

    def test_trade_schema_negative_validation(self) -> None:
        """Verify Trade model rejects invalid or missing execution sides without implicit conversion."""
        now = datetime.now(UTC)

        # Invalid side "LONG"
        with pytest.raises(ValidationError):
            Trade(
                trade_id="trd_01",
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                side="LONG",  # type: ignore[arg-type]
                price=50000.0,
                quantity=1.0,
            )

        # Empty string side ""
        with pytest.raises(ValidationError):
            Trade(
                trade_id="trd_01",
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                side="",  # type: ignore[arg-type]
                price=50000.0,
                quantity=1.0,
            )

        # None side
        with pytest.raises(ValidationError):
            Trade(
                trade_id="trd_01",
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                side=None,  # type: ignore[arg-type]
                price=50000.0,
                quantity=1.0,
            )

        # Missing required side argument
        with pytest.raises(ValidationError):
            Trade(  # type: ignore[call-arg]
                trade_id="trd_01",
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                price=50000.0,
                quantity=1.0,
            )

    def test_order_schema_negative_validation(self) -> None:
        """Verify Order model rejects invalid or missing execution sides without implicit conversion."""
        now = datetime.now(UTC)

        # Invalid string "INVALID"
        with pytest.raises(ValidationError):
            Order(
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                side="INVALID",  # type: ignore[arg-type]
                quantity=1.0,
            )

        # Integer 123
        with pytest.raises(ValidationError):
            Order(
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                side=123,  # type: ignore[arg-type]
                quantity=1.0,
            )

        # Missing required side argument
        with pytest.raises(ValidationError):
            Order(  # type: ignore[call-arg]
                order_id="ord_01",
                timestamp=now,
                symbol="BTC-USDT",
                quantity=1.0,
            )


class TestResearchDomainModels:
    """Test suite for Feature, Signal, Hypothesis, Experiment, ValidationResult, Metric, Report models."""

    def test_feature_and_signal_validation(self) -> None:
        """Verify Feature and Signal weight validation."""
        feature = Feature(name="vol_atr_14", category="volatility", lookback_window=14, is_stationary=True)
        assert feature.is_stationary is True

        now = datetime.now(UTC)
        signal = Signal(timestamp=now, symbol="BTC-USDT", weight=0.75)
        assert signal.weight == 0.75

        # Signal weight out of bounds > 1.0
        with pytest.raises(ValidationError):
            Signal(timestamp=now, symbol="BTC-USDT", weight=1.5)

    def test_hypothesis_experiment_validation_result_and_report(self) -> None:
        """Verify complete research lifecycle models."""
        hypothesis = Hypothesis(
            hypothesis_id="hyp_001",
            null_hypothesis="SR <= 0.0",
            alternative_hypothesis="SR > 0.0",
            target_assets=["BTC-USDT"],
            pre_registered_trials=10,
        )
        experiment = Experiment(
            experiment_id="exp_001",
            title="Intraday Momentum Test",
            researcher="Dr. Quant",
            hypothesis=hypothesis,
        )
        assert experiment.hypothesis.pre_registered_trials == 10

        metric = Metric(name="sharpe_ratio", value=1.85, unit="ratio")
        val_result = ValidationResult(
            experiment_id="exp_001",
            probabilistic_sharpe_ratio=0.98,
            deflated_sharpe_ratio=0.96,
            p_value=0.01,
            is_statistically_significant=True,
            metrics=[metric],
        )
        assert val_result.is_statistically_significant is True

        report = Report(
            report_id="rep_001",
            experiment_id="exp_001",
            validation_result=val_result,
            sha256_hash="f" * 64,
        )
        assert report.sha256_hash == "f" * 64
        assert report.to_dict()["report_id"] == "rep_001"
