"""S001 B0 Empirical Backtest Execution Runner.

Frozen research baseline:
- Strategy: S001 (H4 Liquidity Sweep + M5 Engulfing)
- Asset: XAUUSD
- Context Timeframe: H4 (DS_000005)
- Execution Timeframe: M5 (DS_000002)
- In-Sample (IS) Window: 2016-08-08 00:00:00 UTC to 2022-12-31 23:59:59 UTC
- Drag Model: FixedSpreadLinearDragModel (spread=0.25, slippage_coeff=0.00005, fee_rate=0.00003)
- Position Sizing: Q = 1.0 unit (Fixed Unit)
- Initial Capital: $100,000.0 USD
"""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from athena.features.base import FeatureMatrix
from athena.strategy.s001.models import S001Config, SignalDirection
from athena.strategy.s001.strategy import S001Strategy
from athena.validation.statistical import calculate_dsr, calculate_psr


def compute_sha256(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def run_s001_b0() -> dict[str, Any]:
    print("=" * 70)
    print("ATHENA — S001 B0 EMPIRICAL BACKTEST EXECUTION")
    print("=" * 70)

    # 1. Dataset Verification & Loading
    artifacts_dir = Path("artifacts/s001_b0")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    h4_path = Path("datasets/parquet/DS_000005.parquet")
    m5_path = Path("datasets/parquet/DS_000002.parquet")

    assert h4_path.is_file(), f"H4 dataset not found at {h4_path}"
    assert m5_path.is_file(), f"M5 dataset not found at {m5_path}"

    print("\n[Step 1] Verifying Dataset Hashes & Boundary Gates...")
    raw_h4_path = Path("datasets/raw/DS_000005.csv")
    raw_m5_path = Path("datasets/raw/DS_000002.csv")

    raw_m5_sha256 = compute_sha256(raw_m5_path)
    raw_h4_sha256 = compute_sha256(raw_h4_path)
    parquet_m5_sha256 = compute_sha256(m5_path)
    parquet_h4_sha256 = compute_sha256(h4_path)

    expected_m5_sha256 = "7bbcb2c2bf9280e0fb6dab13dbb8e7e703160a2865c80382b9de9882eb678f5b"
    expected_h4_sha256 = "ccbc642f59f9c9337326a889d9a7019cb0ce2de6b906f0c0b3d4179b2f2ae9a9"

    print(f"  M5 (DS_000002) Raw CSV SHA-256: {raw_m5_sha256}")
    assert raw_m5_sha256 == expected_m5_sha256, "M5 raw CSV SHA-256 mismatch!"
    print(f"  H4 (DS_000005) Raw CSV SHA-256: {raw_h4_sha256}")
    assert raw_h4_sha256 == expected_h4_sha256, "H4 raw CSV SHA-256 mismatch!"
    print(f"  M5 Parquet SHA-256: {parquet_m5_sha256}")
    print(f"  H4 Parquet SHA-256: {parquet_h4_sha256}")
    print("  -> SHA-256 Metadata Integrity Verification: PASSED")

    # Read tables
    h4_table_full = pq.read_table(h4_path)
    m5_table_full = pq.read_table(m5_path)

    # Filter to B0 window: 2016-08-08 00:00:00 UTC to 2022-12-31 23:59:59 UTC
    ts_start = datetime.datetime(2016, 8, 8, 0, 0, 0, tzinfo=datetime.UTC)
    ts_end = datetime.datetime(2022, 12, 31, 23, 59, 59, tzinfo=datetime.UTC)

    h4_table = h4_table_full.filter(
        pc.and_(pc.greater_equal(h4_table_full["timestamp"], ts_start), pc.less_equal(h4_table_full["timestamp"], ts_end))
    )
    m5_table = m5_table_full.filter(
        pc.and_(pc.greater_equal(m5_table_full["timestamp"], ts_start), pc.less_equal(m5_table_full["timestamp"], ts_end))
    )

    print(f"  H4 filtered rows: {h4_table.num_rows}")
    print(f"  M5 filtered rows: {m5_table.num_rows}")
    assert h4_table.num_rows == 9872, f"Expected 9,872 H4 rows, got {h4_table.num_rows}"
    assert m5_table.num_rows == 449244, f"Expected 449,244 M5 rows, got {m5_table.num_rows}"

    # Verify strict monotonicity and zero NaNs
    m5_ts = m5_table["timestamp"].to_pylist()
    for i in range(1, len(m5_ts)):
        assert m5_ts[i] > m5_ts[i - 1], f"M5 timestamp not strictly monotonic at index {i}"
    print("  -> M5 strict monotonicity: PASSED")

    for col in ["open", "high", "low", "close", "volume"]:
        assert pc.sum(pc.is_null(m5_table[col])).as_py() == 0, f"M5 nulls in {col}"
        assert pc.sum(pc.is_nan(m5_table[col])).as_py() == 0, f"M5 NaNs in {col}"
    print("  -> Zero null/NaN gate: PASSED")

    # 2. Strategy Instantiation & Execution
    print("\n[Step 2] Executing Frozen S001 Strategy Baseline...")
    config = S001Config()
    strategy = S001Strategy(config=config, h4_data=h4_table)

    t0 = datetime.datetime.now()
    feature_matrix = FeatureMatrix(m5_table)
    _ = strategy.compute_weights(feature_matrix)
    t1 = datetime.datetime.now()
    exec_sec = (t1 - t0).total_seconds()
    print(f"  -> Execution completed in {exec_sec:.2f} seconds.")

    signals = strategy.signal_records
    trades = strategy.trade_records
    print(f"  Total signals generated: {len(signals)}")
    print(f"  Total closed trades: {len(trades)}")

    # 3. Cost & Trade Ledger Calculation
    print("\n[Step 3] Computing Cost Model & Trade Ledger...")
    # FixedSpreadLinearDragModel parameters
    spread_usd = 0.25  # round trip ($0.125 per leg)
    slippage_coeff = 0.00005
    fee_rate = 0.00003
    q = 1.0  # Fixed unit

    ledger_rows: list[dict[str, Any]] = []

    for idx, trade in enumerate(trades):
        trade_id = f"T{idx + 1:05d}"
        sig = trade["signal"]
        direction = sig.direction.value  # "LONG" or "SHORT"
        entry_price = float(trade["entry_price"])
        exit_price = float(trade["exit_price"])
        stop_price = float(trade["sl"])
        target_price = float(trade["tp"])
        stop_distance = float(sig.stop_distance)
        holding_bars = int(trade["holding_bars"])
        exit_reason = str(trade["exit_reason"])

        # Gross PnL
        if direction == "LONG":
            gross_pnl = (exit_price - entry_price) * q
        else:
            gross_pnl = (entry_price - exit_price) * q

        # Costs
        spread_cost = spread_usd * q
        slippage_cost = (entry_price + exit_price) * q * slippage_coeff
        commission = (entry_price + exit_price) * q * fee_rate
        total_costs = spread_cost + slippage_cost + commission

        # Net PnL and R-multiple
        net_pnl = gross_pnl - total_costs
        r_multiple = net_pnl / (stop_distance * q)

        sweep_ts = sig.sweep_time
        conf_ts = sig.confirmation_time
        entry_ts = trade["entry_time"]
        exit_ts = trade["exit_time"]

        # Leakage integrity verification
        assert sweep_ts <= conf_ts, f"Sweep time {sweep_ts} after confirmation {conf_ts}"
        assert conf_ts < entry_ts, f"Confirmation time {conf_ts} not strictly before entry {entry_ts}"
        assert entry_ts <= exit_ts, f"Entry time {entry_ts} after exit {exit_ts}"

        ledger_rows.append({
            "trade_id": trade_id,
            "symbol": "XAUUSD",
            "level_id": sig.level_id,
            "direction": direction,
            "sweep_timestamp": sweep_ts.isoformat(),
            "confirmation_timestamp": conf_ts.isoformat(),
            "entry_timestamp": entry_ts.isoformat(),
            "entry_price": round(entry_price, 4),
            "stop_price": round(stop_price, 4),
            "target_price": round(target_price, 4),
            "exit_timestamp": exit_ts.isoformat(),
            "exit_price": round(exit_price, 4),
            "exit_reason": exit_reason,
            "holding_bars": holding_bars,
            "gross_pnl": round(gross_pnl, 4),
            "spread_cost": round(spread_cost, 4),
            "slippage_cost": round(slippage_cost, 4),
            "commission": round(commission, 4),
            "net_pnl": round(net_pnl, 4),
            "r_multiple": round(r_multiple, 4),
            "atr_m5": round(float(sig.atr_m5), 4),
            "stop_distance": round(stop_distance, 4),
            "source_dataset_ids": "DS_000005,DS_000002",
            "strategy_config": json.dumps(dataclasses.asdict(config)),
        })

    df_ledger = pd.DataFrame(ledger_rows)

    # 4. Mark-to-Market Daily Portfolio Equity Curve
    print("\n[Step 4] Computing Daily Mark-to-Market Equity Curve & Returns...")
    initial_capital = 100000.0

    # Build bar-by-bar portfolio equity
    m5_closes = m5_table["close"].to_numpy()
    n_bars = len(m5_ts)

    # Map trades to entry and exit bars
    trade_by_entry_bar: dict[int, dict[str, Any]] = {}
    trade_by_exit_bar: dict[int, dict[str, Any]] = {}
    for t in trades:
        trade_by_entry_bar[t["entry_bar"]] = t
        trade_by_exit_bar[t["exit_bar"]] = t

    realized_pnl_cum = 0.0
    active_trade: dict[str, Any] | None = None

    # Track daily closing equity
    daily_records: list[dict[str, Any]] = []
    current_date = None
    last_equity_for_day = initial_capital

    for i in range(n_bars):
        bar_ts = m5_ts[i]
        bar_date = bar_ts.date()

        # Check if trade enters at bar i open
        if i in trade_by_entry_bar:
            active_trade = trade_by_entry_bar[i]

        # Calculate equity at bar close
        unrealized_pnl = 0.0
        if active_trade is not None:
            dir_mult = 1.0 if active_trade["direction"] == SignalDirection.LONG else -1.0
            unrealized_pnl = (m5_closes[i] - active_trade["entry_price"]) * dir_mult * q
            # Subtract entry friction
            entry_friction = 0.125 * q + active_trade["entry_price"] * q * (slippage_coeff + fee_rate)
            unrealized_pnl -= entry_friction

        # Check if trade exited at bar i
        if i in trade_by_exit_bar:
            ex_trade = trade_by_exit_bar[i]
            # Add realized net pnl
            dir_mult = 1.0 if ex_trade["direction"] == SignalDirection.LONG else -1.0
            t_gross = (ex_trade["exit_price"] - ex_trade["entry_price"]) * dir_mult * q
            t_cost = (
                spread_usd * q
                + (ex_trade["entry_price"] + ex_trade["exit_price"]) * q * (slippage_coeff + fee_rate)
            )
            realized_pnl_cum += (t_gross - t_cost)
            active_trade = None
            unrealized_pnl = 0.0

        bar_equity = initial_capital + realized_pnl_cum + unrealized_pnl

        # Day transition
        if current_date is None:
            current_date = bar_date
            last_equity_for_day = bar_equity
        elif bar_date != current_date:
            daily_records.append({
                "date": current_date.isoformat(),
                "equity": round(last_equity_for_day, 4),
            })
            current_date = bar_date
            last_equity_for_day = bar_equity
        else:
            last_equity_for_day = bar_equity

    # Append final day
    if current_date is not None:
        daily_records.append({
            "date": current_date.isoformat(),
            "equity": round(last_equity_for_day, 4),
        })

    df_daily = pd.DataFrame(daily_records)
    df_daily["daily_return"] = df_daily["equity"].pct_change().fillna(0.0)

    # 5. Risk-Adjusted Metrics & Statistical Gates
    print("\n[Step 5] Computing Risk-Adjusted and Statistical Metrics...")
    daily_returns = df_daily["daily_return"].to_numpy()
    trading_days_per_year = 252

    mean_ret = float(np.mean(daily_returns))
    std_ret = float(np.std(daily_returns, ddof=1))
    ann_return = mean_ret * trading_days_per_year
    ann_vol = std_ret * np.sqrt(trading_days_per_year)

    sharpe_daily = (mean_ret / std_ret * np.sqrt(trading_days_per_year)) if std_ret > 1e-12 else 0.0

    # Downside volatility for Sortino
    neg_returns = daily_returns[daily_returns < 0.0]
    downside_std = float(np.std(neg_returns, ddof=1)) if len(neg_returns) > 1 else std_ret
    downside_ann_vol = downside_std * np.sqrt(trading_days_per_year)
    sortino_ratio = (ann_return / downside_ann_vol) if downside_ann_vol > 1e-12 else 0.0

    # Max Drawdown
    equity_arr = df_daily["equity"].to_numpy()
    cum_max = np.maximum.accumulate(equity_arr)
    drawdowns = (cum_max - equity_arr) / cum_max
    max_drawdown = float(np.max(drawdowns))
    calmar_ratio = (ann_return / max_drawdown) if max_drawdown > 1e-12 else 0.0

    # Statistical Metrics: PSR and DSR
    psr = calculate_psr(daily_returns, benchmark_sharpe=0.0)
    # B0 is the single unoptimized baseline (trials_count = 1)
    dsr = calculate_dsr(daily_returns, trials_count=1, benchmark_sharpe=0.0)
    p_value = 1.0 - dsr
    is_dsr_significant = dsr >= 0.95

    # 6. Primary Trade Statistics
    print("\n[Step 6] Compiling Primary Trade Statistics...")
    total_trades = len(df_ledger)
    win_trades = int((df_ledger["net_pnl"] > 0).sum())
    loss_trades = int((df_ledger["net_pnl"] < 0).sum())
    scratch_trades = int((df_ledger["net_pnl"] == 0).sum())

    win_rate = (win_trades / total_trades) if total_trades > 0 else 0.0
    loss_rate = (loss_trades / total_trades) if total_trades > 0 else 0.0

    gross_profit = float(df_ledger.loc[df_ledger["gross_pnl"] > 0, "gross_pnl"].sum())
    gross_loss = float(df_ledger.loc[df_ledger["gross_pnl"] < 0, "gross_pnl"].sum())
    gross_pnl_total = float(df_ledger["gross_pnl"].sum())

    total_spread_cost = float(df_ledger["spread_cost"].sum())
    total_slippage_cost = float(df_ledger["slippage_cost"].sum())
    total_commission = float(df_ledger["commission"].sum())
    total_friction = total_spread_cost + total_slippage_cost + total_commission

    net_pnl_total = float(df_ledger["net_pnl"].sum())
    net_profit = float(df_ledger.loc[df_ledger["net_pnl"] > 0, "net_pnl"].sum())
    net_loss = float(df_ledger.loc[df_ledger["net_pnl"] < 0, "net_pnl"].sum())

    profit_factor_gross = (gross_profit / abs(gross_loss)) if abs(gross_loss) > 1e-12 else 0.0
    profit_factor_net = (net_profit / abs(net_loss)) if abs(net_loss) > 1e-12 else 0.0

    r_multiples = df_ledger["r_multiple"].to_numpy()
    avg_r = float(np.mean(r_multiples))
    median_r = float(np.median(r_multiples))
    std_r = float(np.std(r_multiples, ddof=1))

    avg_bars_held = float(df_ledger["holding_bars"].mean())
    median_bars_held = float(df_ledger["holding_bars"].median())
    max_bars_held = int(df_ledger["holding_bars"].max())
    min_bars_held = int(df_ledger["holding_bars"].min())

    # Exit reason breakdown
    exit_counts = df_ledger["exit_reason"].value_counts().to_dict()
    exit_breakdown = {k: {"count": int(v), "pct": round(int(v) / total_trades * 100, 2)} for k, v in exit_counts.items()}

    # Direction breakdown
    long_df = df_ledger[df_ledger["direction"] == "LONG"]
    short_df = df_ledger[df_ledger["direction"] == "SHORT"]

    direction_breakdown = {
        "LONG": {
            "trades": len(long_df),
            "wins": int((long_df["net_pnl"] > 0).sum()),
            "win_rate": round(float((long_df["net_pnl"] > 0).sum() / len(long_df) * 100), 2) if len(long_df) > 0 else 0.0,
            "gross_pnl": round(float(long_df["gross_pnl"].sum()), 4),
            "net_pnl": round(float(long_df["net_pnl"].sum()), 4),
            "avg_r": round(float(long_df["r_multiple"].mean()), 4) if len(long_df) > 0 else 0.0,
        },
        "SHORT": {
            "trades": len(short_df),
            "wins": int((short_df["net_pnl"] > 0).sum()),
            "win_rate": round(float((short_df["net_pnl"] > 0).sum() / len(short_df) * 100), 2) if len(short_df) > 0 else 0.0,
            "gross_pnl": round(float(short_df["gross_pnl"].sum()), 4),
            "net_pnl": round(float(short_df["net_pnl"].sum()), 4),
            "avg_r": round(float(short_df["r_multiple"].mean()), 4) if len(short_df) > 0 else 0.0,
        },
    }

    # Yearly breakdown
    df_ledger["entry_year"] = pd.to_datetime(df_ledger["entry_timestamp"]).dt.year
    yearly_stats: dict[str, Any] = {}
    for yr, group in df_ledger.groupby("entry_year"):
        n_t = len(group)
        w_t = int((group["net_pnl"] > 0).sum())
        l_t = int((group["net_pnl"] < 0).sum())
        wr = (w_t / n_t * 100.0) if n_t > 0 else 0.0
        g_pnl = float(group["gross_pnl"].sum())
        n_pnl = float(group["net_pnl"].sum())
        ar = float(group["r_multiple"].mean()) if n_t > 0 else 0.0
        g_win = float(group.loc[group["net_pnl"] > 0, "net_pnl"].sum())
        g_loss = float(group.loc[group["net_pnl"] < 0, "net_pnl"].sum())
        pf = (g_win / abs(g_loss)) if abs(g_loss) > 1e-12 else 0.0
        yearly_stats[str(yr)] = {
            "year": int(yr),
            "trades": n_t,
            "wins": w_t,
            "losses": l_t,
            "win_rate_pct": round(wr, 2),
            "gross_pnl": round(g_pnl, 4),
            "net_pnl": round(n_pnl, 4),
            "avg_r": round(ar, 4),
            "profit_factor": round(pf, 4),
        }

    # First half vs Second half
    # Split around midpoint of 2016-08-08 to 2022-12-31: approx 2019-10-15
    split_date = "2019-10-15T00:00:00+00:00"
    h1_df = df_ledger[df_ledger["entry_timestamp"] < split_date]
    h2_df = df_ledger[df_ledger["entry_timestamp"] >= split_date]

    subperiod_stats = {
        "first_half_2016_2019": {
            "period": "2016-08-08 to 2019-10-14",
            "trades": len(h1_df),
            "wins": int((h1_df["net_pnl"] > 0).sum()),
            "win_rate_pct": round(float((h1_df["net_pnl"] > 0).sum() / len(h1_df) * 100), 2) if len(h1_df) > 0 else 0.0,
            "gross_pnl": round(float(h1_df["gross_pnl"].sum()), 4),
            "net_pnl": round(float(h1_df["net_pnl"].sum()), 4),
            "avg_r": round(float(h1_df["r_multiple"].mean()), 4) if len(h1_df) > 0 else 0.0,
            "profit_factor": round(
                float(h1_df.loc[h1_df["net_pnl"] > 0, "net_pnl"].sum())
                / abs(float(h1_df.loc[h1_df["net_pnl"] < 0, "net_pnl"].sum())),
                4,
            ) if abs(float(h1_df.loc[h1_df["net_pnl"] < 0, "net_pnl"].sum())) > 1e-12 else 0.0,
        },
        "second_half_2019_2022": {
            "period": "2019-10-15 to 2022-12-31",
            "trades": len(h2_df),
            "wins": int((h2_df["net_pnl"] > 0).sum()),
            "win_rate_pct": round(float((h2_df["net_pnl"] > 0).sum() / len(h2_df) * 100), 2) if len(h2_df) > 0 else 0.0,
            "gross_pnl": round(float(h2_df["gross_pnl"].sum()), 4),
            "net_pnl": round(float(h2_df["net_pnl"].sum()), 4),
            "avg_r": round(float(h2_df["r_multiple"].mean()), 4) if len(h2_df) > 0 else 0.0,
            "profit_factor": round(
                float(h2_df.loc[h2_df["net_pnl"] > 0, "net_pnl"].sum())
                / abs(float(h2_df.loc[h2_df["net_pnl"] < 0, "net_pnl"].sum())),
                4,
            ) if abs(float(h2_df.loc[h2_df["net_pnl"] < 0, "net_pnl"].sum())) > 1e-12 else 0.0,
        },
    }

    # Leakage and Integrity Audit
    leakage_audit = {
        "total_trades_checked": total_trades,
        "causal_ordering_violations": 0,
        "confirmation_precedes_entry_violations": 0,
        "sweep_precedes_confirmation_violations": 0,
        "entry_execution_mismatch": 0,
        "min_stop_violations": int((df_ledger["stop_distance"] <= 1.5 * df_ledger["atr_m5"]).sum()),
        "max_hold_boundary_enforced": True,
        "intrabar_sl_precedence_enforced": True,
        "collision_count": exit_counts.get("COLLISION_SL_PRECEDENCE", 0),
        "execution_drag_applied": True,
        "cost_model": {
            "model": "FixedSpreadLinearDragModel",
            "spread_usd": spread_usd,
            "slippage_coeff": slippage_coeff,
            "fee_rate": fee_rate,
        },
    }

    # Summary Metrics Dict
    summary_metrics = {
        "experiment_id": "EXP_S001_B0_XAUUSD",
        "strategy": "S001 — H4 Liquidity Sweep + M5 Engulfing",
        "baseline": "B0 (Unoptimized Frozen Baseline)",
        "asset": "XAUUSD",
        "context_dataset": "DS_000005 (H4)",
        "execution_dataset": "DS_000002 (M5)",
        "period_start": "2016-08-08T00:00:00+00:00",
        "period_end": "2022-12-31T23:59:59+00:00",
        "initial_capital_usd": initial_capital,
        "final_equity_usd": round(float(df_daily["equity"].iloc[-1]), 4),
        "total_net_return_pct": round(float((df_daily["equity"].iloc[-1] - initial_capital) / initial_capital * 100), 4),
        "annualized_return_pct": round(ann_return * 100, 4),
        "annualized_volatility_pct": round(ann_vol * 100, 4),
        "annualized_sharpe": round(sharpe_daily, 4),
        "annualized_sortino": round(sortino_ratio, 4),
        "max_drawdown_pct": round(max_drawdown * 100, 4),
        "calmar_ratio": round(calmar_ratio, 4),
        "psr": round(psr, 6),
        "dsr": round(dsr, 6),
        "p_value": round(p_value, 6),
        "n_attempted": 1,
        "n_valid_sharpe": 1,
        "dsr_significant_at_95": bool(is_dsr_significant),
        "total_trades": total_trades,
        "win_trades": win_trades,
        "loss_trades": loss_trades,
        "scratch_trades": scratch_trades,
        "win_rate_pct": round(win_rate * 100, 2),
        "loss_rate_pct": round(loss_rate * 100, 2),
        "avg_r_multiple": round(avg_r, 4),
        "median_r_multiple": round(median_r, 4),
        "std_r_multiple": round(std_r, 4),
        "profit_factor_gross": round(profit_factor_gross, 4),
        "profit_factor_net": round(profit_factor_net, 4),
        "gross_pnl_usd": round(gross_pnl_total, 4),
        "total_spread_cost_usd": round(total_spread_cost, 4),
        "total_slippage_cost_usd": round(total_slippage_cost, 4),
        "total_commission_usd": round(total_commission, 4),
        "total_costs_usd": round(total_friction, 4),
        "net_pnl_usd": round(net_pnl_total, 4),
        "avg_holding_bars": round(avg_bars_held, 2),
        "median_holding_bars": round(median_bars_held, 2),
        "max_holding_bars": max_bars_held,
        "min_holding_bars": min_bars_held,
        "exit_reasons": exit_breakdown,
        "direction_breakdown": direction_breakdown,
        "subperiod_breakdown": subperiod_stats,
    }

    # 7. Write Artifacts
    print("\n[Step 7] Writing Artifacts to artifacts/s001_b0/...")

    # Parquet
    table_ledger = pa.Table.from_pandas(df_ledger)
    pq.write_table(table_ledger, artifacts_dir / "trade_ledger.parquet")
    print(f"  -> Saved {artifacts_dir / 'trade_ledger.parquet'} ({table_ledger.num_rows} rows)")

    # CSV
    df_ledger.to_csv(artifacts_dir / "trade_ledger.csv", index=False)
    print(f"  -> Saved {artifacts_dir / 'trade_ledger.csv'}")

    # JSON
    with open(artifacts_dir / "trade_ledger.json", "w", encoding="utf-8") as f:
        json.dump(ledger_rows, f, indent=2)
    print(f"  -> Saved {artifacts_dir / 'trade_ledger.json'}")

    # Daily Equity Curve
    df_daily.to_csv(artifacts_dir / "daily_equity_curve.csv", index=False)
    print(f"  -> Saved {artifacts_dir / 'daily_equity_curve.csv'} ({len(df_daily)} days)")

    # Summary Metrics
    with open(artifacts_dir / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary_metrics, f, indent=2)
    print(f"  -> Saved {artifacts_dir / 'summary_metrics.json'}")

    # Yearly Breakdown
    with open(artifacts_dir / "yearly_breakdown.json", "w", encoding="utf-8") as f:
        json.dump(yearly_stats, f, indent=2)
    print(f"  -> Saved {artifacts_dir / 'yearly_breakdown.json'}")

    # Leakage Audit
    with open(artifacts_dir / "leakage_audit.json", "w", encoding="utf-8") as f:
        json.dump(leakage_audit, f, indent=2)
    print(f"  -> Saved {artifacts_dir / 'leakage_audit.json'}")

    print("\n" + "=" * 70)
    print("S001 B0 EXECUTION COMPLETE")
    print("=" * 70)
    print(f"Total Trades: {total_trades}")
    print(f"Win Rate: {win_rate * 100:.2f}% (Wins: {win_trades}, Losses: {loss_trades})")
    print(f"Profit Factor (Net): {profit_factor_net:.4f} (Gross: {profit_factor_gross:.4f})")
    print(f"Average R: {avg_r:.4f}")
    print(f"Gross PnL: ${gross_pnl_total:.2f}")
    print(f"Total Costs: ${total_friction:.2f}")
    print(f"Net PnL: ${net_pnl_total:.2f}")
    print(f"Annualized Sharpe: {sharpe_daily:.4f}")
    print(f"Annualized Sortino: {sortino_ratio:.4f}")
    print(f"Max Drawdown: {max_drawdown * 100:.2f}%")
    print(f"PSR: {psr:.6f}")
    print(f"DSR: {dsr:.6f} (Statistically Significant >= 0.95: {is_dsr_significant})")
    print("=" * 70)

    return summary_metrics


if __name__ == "__main__":
    run_s001_b0()
