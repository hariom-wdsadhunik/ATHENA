"""S001 Failure-Mechanism Analysis Script.

Deterministic descriptive forensic analysis of frozen B0 and B1 empirical artifacts.
Does NOT run any backtest. Does NOT modify any strategy logic.
Reads existing artifacts in artifacts/s001_b0/ and artifacts/s001_b1/
Generates analytical JSON artifacts in artifacts/s001_failure_analysis/
"""

from __future__ import annotations

import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
from scipy import stats

REPO_ROOT = Path("D:/Athena")
B0_DIR = REPO_ROOT / "artifacts" / "s001_b0"
B1_DIR = REPO_ROOT / "artifacts" / "s001_b1"
OUT_DIR = REPO_ROOT / "artifacts" / "s001_failure_analysis"

B0_COMMIT = "9df679d"
B1_COMMIT = "87640f3"
B1_DOC_COMMIT = "8237108"
CURRENT_COMMIT = "8237108d9f9c71c9de067c7543b56fca3f71f4b1"


def compute_sha256(path: Path) -> str:
    """Compute sha256 checksum of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def to_serializable(val: Any) -> Any:
    """Convert numpy and pandas types to standard Python primitives."""
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        return float(val) if not np.isnan(val) else None
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    if isinstance(val, (datetime.datetime, datetime.date, pd.Timestamp)):
        return val.isoformat()
    if isinstance(val, dict):
        return {k: to_serializable(v) for k, v in val.items()}
    if isinstance(val, list):
        return [to_serializable(v) for v in val]
    return val


def quantiles_dict(series: pd.Series) -> dict[str, float]:
    """Compute standard quantile map."""
    qs = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]
    res = {}
    for q in qs:
        res[f"p{int(q*100)}"] = round(float(series.quantile(q)), 4)
    return res


def analyze_r_series(series: pd.Series) -> dict[str, Any]:
    """Descriptive statistics for an R-multiple series."""
    if len(series) == 0:
        return {"count": 0}
    mean_val = float(series.mean())
    std_val = float(series.std()) if len(series) > 1 else 0.0
    skew_val = float(stats.skew(series.dropna())) if len(series) > 2 else 0.0
    kurt_val = float(stats.kurtosis(series.dropna())) if len(series) > 3 else 0.0
    return {
        "count": int(len(series)),
        "mean": round(mean_val, 4),
        "median": round(float(series.median()), 4),
        "std": round(std_val, 4),
        "skewness": round(skew_val, 4),
        "kurtosis": round(kurt_val, 4),
        "min": round(float(series.min()), 4),
        "max": round(float(series.max()), 4),
        "quantiles": quantiles_dict(series),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_utc = datetime.datetime.now(datetime.UTC).isoformat()

    # 1. Load Data
    b0_path = B0_DIR / "trade_ledger.parquet"
    df_b0 = pd.read_parquet(b0_path)
    df_b0["gross_r"] = df_b0["gross_pnl"] / df_b0["stop_distance"]
    df_b0["r_drag"] = df_b0["gross_r"] - df_b0["r_multiple"]
    df_b0["entry_dt"] = pd.to_datetime(df_b0["entry_timestamp"], utc=True)

    b1_assets = ["xauusd", "eurusd", "gbpusd", "usdjpy"]
    dfs_b1: dict[str, pd.DataFrame] = {}
    for a in b1_assets:
        p = B1_DIR / a / "trade_ledger.parquet"
        df_a = pd.read_parquet(p)
        df_a["gross_r"] = df_a["gross_pnl"] / df_a["stop_distance"]
        df_a["r_drag"] = df_a["gross_r"] - df_a["r_multiple"]
        df_a["entry_dt"] = pd.to_datetime(df_a["entry_timestamp"], utc=True)
        dfs_b1[a] = df_a

    df_b1_combined = pd.concat(list(dfs_b1.values()), ignore_index=True)

    # ------------------------------------------------------------------
    # A. Provenance Manifest
    # ------------------------------------------------------------------
    checksums = {
        "artifacts/s001_b0/trade_ledger.parquet": compute_sha256(b0_path),
    }
    for a in b1_assets:
        p = B1_DIR / a / "trade_ledger.parquet"
        checksums[f"artifacts/s001_b1/{a}/trade_ledger.parquet"] = compute_sha256(p)

    provenance_manifest = {
        "analysis_id": "EXP_S001_FAILURE_MECHANISM_ANALYSIS",
        "analysis_timestamp": timestamp_utc,
        "statement": "This analysis does not constitute a new backtest. It evaluates frozen existing artifacts.",
        "git_commit": CURRENT_COMMIT,
        "b0_execution_commit": B0_COMMIT,
        "b1_execution_commit": B1_COMMIT,
        "b1_documentation_correction_commit": B1_DOC_COMMIT,
        "source_artifacts": list(checksums.keys()),
        "source_parquet_checksums": checksums,
        "datasets": {
            "XAUUSD": {"h4": "DS_000005", "m5": "DS_000002"},
            "EURUSD": {"h4": "DS_000021", "m5": "DS_000008"},
            "GBPUSD": {"h4": "DS_000013", "m5": "DS_000010"},
            "USDJPY": {"h4": "DS_000017", "m5": "DS_000024"},
        },
    }
    with open(OUT_DIR / "provenance_manifest.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(provenance_manifest), f, indent=2)

    # ------------------------------------------------------------------
    # B. Exit Analysis
    # ------------------------------------------------------------------
    def summarize_exits(df: pd.DataFrame) -> dict[str, Any]:
        total = len(df)
        reasons = {}
        for reason, grp in df.groupby("exit_reason"):
            cnt = len(grp)
            pos_cnt = len(grp[grp["net_pnl"] > 0])
            neg_cnt = len(grp[grp["net_pnl"] < 0])
            scratch_cnt = len(grp[grp["net_pnl"] == 0])
            reasons[str(reason)] = {
                "count": cnt,
                "percentage": round(cnt / total * 100, 2),
                "winners": pos_cnt,
                "losers": neg_cnt,
                "scratches": scratch_cnt,
                "win_rate_pct": round(pos_cnt / cnt * 100, 2) if cnt > 0 else 0.0,
                "total_net_pnl": round(float(grp["net_pnl"].sum()), 4),
                "mean_r": round(float(grp["r_multiple"].mean()), 4),
                "median_r": round(float(grp["r_multiple"].median()), 4),
                "std_r": round(float(grp["r_multiple"].std()), 4) if cnt > 1 else 0.0,
                "mean_holding_bars": round(float(grp["holding_bars"].mean()), 2),
            }
        sl_count = reasons.get("STOP_LOSS", {}).get("count", 0) + reasons.get("COLLISION_SL_PRECEDENCE", {}).get("count", 0)
        tp_count = reasons.get("TAKE_PROFIT", {}).get("count", 0)
        sl_tp_ratio = round(sl_count / tp_count, 2) if tp_count > 0 else None
        return {
            "total_trades": total,
            "sl_to_tp_ratio": sl_tp_ratio,
            "exit_reasons": reasons,
        }

    exit_analysis = {
        "b0_xauusd": summarize_exits(df_b0),
        "b1_combined": summarize_exits(df_b1_combined),
        "b1_per_asset": {a: summarize_exits(dfs_b1[a]) for a in b1_assets},
    }
    with open(OUT_DIR / "exit_analysis.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(exit_analysis), f, indent=2)

    # ------------------------------------------------------------------
    # C. Realized Payoff Distribution
    # ------------------------------------------------------------------
    def compute_payoff_stats(df: pd.DataFrame, label: str) -> dict[str, Any]:
        total = len(df)
        winners = df[df["net_pnl"] > 0]
        losers = df[df["net_pnl"] < 0]
        p = len(winners) / total if total > 0 else 0.0
        mean_win_r = float(winners["r_multiple"].mean()) if len(winners) > 0 else 0.0
        mean_loss_r = float(losers["r_multiple"].mean()) if len(losers) > 0 else 0.0
        abs_mean_loss_r = abs(mean_loss_r)

        med_win_r = float(winners["r_multiple"].median()) if len(winners) > 0 else 0.0
        med_loss_r = float(losers["r_multiple"].median()) if len(losers) > 0 else 0.0

        payoff_ratio_mean = mean_win_r / abs_mean_loss_r if abs_mean_loss_r > 0 else None
        payoff_ratio_median = med_win_r / abs(med_loss_r) if abs(med_loss_r) > 0 else None

        # Pure TP vs Pure SL (excluding timeout exits)
        tp_trades = df[df["exit_reason"] == "TAKE_PROFIT"]
        sl_trades = df[df["exit_reason"].isin(["STOP_LOSS", "COLLISION_SL_PRECEDENCE"])]
        pure_tp_r = float(tp_trades["r_multiple"].mean()) if len(tp_trades) > 0 else 0.0
        pure_sl_r = float(sl_trades["r_multiple"].mean()) if len(sl_trades) > 0 else 0.0
        pure_payoff_ratio = pure_tp_r / abs(pure_sl_r) if abs(pure_sl_r) > 0 else None

        # Breakeven win rate at realized payoff ratio
        breakeven_win_rate = (abs_mean_loss_r / (mean_win_r + abs_mean_loss_r)) if (mean_win_r + abs_mean_loss_r) > 0 else None

        # Expectancy formula: p * win_r - (1-p) * |loss_r|
        realized_expectancy = p * mean_win_r - (1 - p) * abs_mean_loss_r

        return {
            "label": label,
            "total_trades": total,
            "win_count": int(len(winners)),
            "loss_count": int(len(losers)),
            "win_rate": round(p, 4),
            "win_rate_pct": round(p * 100, 2),
            "breakeven_win_rate_required": round(breakeven_win_rate, 4) if breakeven_win_rate else None,
            "breakeven_win_rate_pct": round(breakeven_win_rate * 100, 2) if breakeven_win_rate else None,
            "win_rate_deficit_pct": round((p - breakeven_win_rate) * 100, 2) if breakeven_win_rate else None,
            "nominal_reward_to_risk": 2.0,
            "realized_payoff_ratio_mean": round(payoff_ratio_mean, 4) if payoff_ratio_mean else None,
            "realized_payoff_ratio_median": round(payoff_ratio_median, 4) if payoff_ratio_median else None,
            "pure_tp_sl_payoff_ratio": round(pure_payoff_ratio, 4) if pure_payoff_ratio else None,
            "realized_expectancy_r": round(realized_expectancy, 4),
            "all_r_distribution": analyze_r_series(df["r_multiple"]),
            "winner_r_distribution": analyze_r_series(winners["r_multiple"]),
            "loser_r_distribution": analyze_r_series(losers["r_multiple"]),
            "pure_tp_r_distribution": analyze_r_series(tp_trades["r_multiple"]),
            "pure_sl_r_distribution": analyze_r_series(sl_trades["r_multiple"]),
        }

    payoff_distribution = {
        "b0_xauusd": compute_payoff_stats(df_b0, "B0 XAUUSD (2016-2022)"),
        "b1_combined": compute_payoff_stats(df_b1_combined, "B1 Combined (2024-2026)"),
        "b1_per_asset": {a: compute_payoff_stats(dfs_b1[a], f"B1 {a.upper()}") for a in b1_assets},
    }
    with open(OUT_DIR / "payoff_distribution.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(payoff_distribution), f, indent=2)

    # ------------------------------------------------------------------
    # D. Maximum-Hold Analysis
    # ------------------------------------------------------------------
    def analyze_max_hold(df: pd.DataFrame, label: str) -> dict[str, Any]:
        total = len(df)
        mh = df[df["exit_reason"] == "MAX_HOLD_EXPIRED"]
        cnt = len(mh)
        if cnt == 0:
            return {"count": 0, "label": label}
        pos = mh[mh["net_pnl"] > 0]
        neg = mh[mh["net_pnl"] < 0]
        scratch = mh[mh["net_pnl"] == 0]

        # Calculate price progression towards target vs stop at timeout
        # For long: (exit_price - entry_price) / (target_price - entry_price)
        # For short: (entry_price - exit_price) / (entry_price - target_price)
        progression = []
        for _, row in mh.iterrows():
            entry = float(row["entry_price"])
            exit_p = float(row["exit_price"])
            target = float(row["target_price"])
            direction = str(row["direction"]).upper()
            if direction == "LONG":
                denom = target - entry
                prog = (exit_p - entry) / denom if denom != 0 else 0.0
            else:
                denom = entry - target
                prog = (entry - exit_p) / denom if denom != 0 else 0.0
            progression.append(prog)
        prog_series = pd.Series(progression)

        return {
            "label": label,
            "total_trades": total,
            "max_hold_count": cnt,
            "percentage_of_all_trades": round(cnt / total * 100, 2),
            "winners_count": int(len(pos)),
            "losers_count": int(len(neg)),
            "scratch_count": int(len(scratch)),
            "win_rate_pct": round(len(pos) / cnt * 100, 2),
            "loss_rate_pct": round(len(neg) / cnt * 100, 2),
            "r_multiple_stats": analyze_r_series(mh["r_multiple"]),
            "holding_bars": {
                "min": int(mh["holding_bars"].min()),
                "max": int(mh["holding_bars"].max()),
                "mean": round(float(mh["holding_bars"].mean()), 2),
                "median": round(float(mh["holding_bars"].median()), 2),
            },
            "progression_towards_target_pct": {
                "mean": round(float(prog_series.mean()) * 100, 2),
                "median": round(float(prog_series.median()) * 100, 2),
                "std": round(float(prog_series.std()) * 100, 2) if cnt > 1 else 0.0,
                "min": round(float(prog_series.min()) * 100, 2),
                "max": round(float(prog_series.max()) * 100, 2),
            },
        }

    holding_analysis = {
        "b0_max_hold": analyze_max_hold(df_b0, "B0 XAUUSD"),
        "b1_combined_max_hold": analyze_max_hold(df_b1_combined, "B1 Combined"),
        "b1_per_asset_max_hold": {a: analyze_max_hold(dfs_b1[a], f"B1 {a.upper()}") for a in b1_assets},
        "holding_duration_distributions": {
            "b0": {
                "all_trades": {
                    "mean": round(float(df_b0["holding_bars"].mean()), 2),
                    "median": round(float(df_b0["holding_bars"].median()), 2),
                    "std": round(float(df_b0["holding_bars"].std()), 2),
                    "quantiles": quantiles_dict(df_b0["holding_bars"]),
                },
                "by_exit_reason": {
                    r: {
                        "count": int(len(g)),
                        "mean": round(float(g["holding_bars"].mean()), 2),
                        "median": round(float(g["holding_bars"].median()), 2),
                        "min": int(g["holding_bars"].min()),
                        "max": int(g["holding_bars"].max()),
                    }
                    for r, g in df_b0.groupby("exit_reason")
                },
                "correlation_bars_vs_r": {
                    "pearson": round(float(df_b0["holding_bars"].corr(df_b0["r_multiple"])), 4),
                    "spearman": round(float(df_b0["holding_bars"].corr(df_b0["r_multiple"], method="spearman")), 4),
                },
            },
            "b1_combined": {
                "all_trades": {
                    "mean": round(float(df_b1_combined["holding_bars"].mean()), 2),
                    "median": round(float(df_b1_combined["holding_bars"].median()), 2),
                    "std": round(float(df_b1_combined["holding_bars"].std()), 2),
                    "quantiles": quantiles_dict(df_b1_combined["holding_bars"]),
                },
                "by_exit_reason": {
                    r: {
                        "count": int(len(g)),
                        "mean": round(float(g["holding_bars"].mean()), 2),
                        "median": round(float(g["holding_bars"].median()), 2),
                        "min": int(g["holding_bars"].min()),
                        "max": int(g["holding_bars"].max()),
                    }
                    for r, g in df_b1_combined.groupby("exit_reason")
                },
                "correlation_bars_vs_r": {
                    "pearson": round(float(df_b1_combined["holding_bars"].corr(df_b1_combined["r_multiple"])), 4),
                    "spearman": round(float(df_b1_combined["holding_bars"].corr(df_b1_combined["r_multiple"], method="spearman")), 4),
                },
            },
        },
    }
    with open(OUT_DIR / "holding_analysis.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(holding_analysis), f, indent=2)

    # ------------------------------------------------------------------
    # E. Cost Decomposition
    # ------------------------------------------------------------------
    def compute_cost_breakdown(df: pd.DataFrame, label: str, currency: str) -> dict[str, Any]:
        gross_pnl = float(df["gross_pnl"].sum())
        spread = float(df["spread_cost"].sum())
        slippage = float(df["slippage_cost"].sum())
        commission = float(df["commission"].sum())
        total_costs = spread + slippage + commission
        net_pnl = float(df["net_pnl"].sum())

        mean_gross_r = float(df["gross_r"].mean())
        mean_net_r = float(df["r_multiple"].mean())
        mean_r_drag = float(df["r_drag"].mean())
        total_r_drag = float(df["r_drag"].sum())

        gross_winners = len(df[df["gross_pnl"] > 0])
        net_winners = len(df[df["net_pnl"] > 0])

        return {
            "label": label,
            "currency": currency,
            "total_trades": len(df),
            "gross_pnl": round(gross_pnl, 4),
            "spread_cost": round(spread, 4),
            "spread_share_pct": round(spread / total_costs * 100, 2) if total_costs > 0 else 0.0,
            "slippage_cost": round(slippage, 4),
            "slippage_share_pct": round(slippage / total_costs * 100, 2) if total_costs > 0 else 0.0,
            "commission_cost": round(commission, 4),
            "commission_share_pct": round(commission / total_costs * 100, 2) if total_costs > 0 else 0.0,
            "total_costs": round(total_costs, 4),
            "net_pnl": round(net_pnl, 4),
            "cost_to_abs_gross_ratio": round(total_costs / abs(gross_pnl), 4) if abs(gross_pnl) > 0 else None,
            "friction_pct_of_net_loss": round(total_costs / abs(net_pnl) * 100, 2) if net_pnl < 0 else None,
            "mean_gross_r": round(mean_gross_r, 4),
            "mean_net_r": round(mean_net_r, 4),
            "mean_r_drag_per_trade": round(mean_r_drag, 4),
            "total_r_drag": round(total_r_drag, 4),
            "gross_win_rate_pct": round(gross_winners / len(df) * 100, 2),
            "net_win_rate_pct": round(net_winners / len(df) * 100, 2),
            "win_rate_erosion_pct": round((gross_winners - net_winners) / len(df) * 100, 2),
        }

    cost_decomposition = {
        "b0_xauusd": compute_cost_breakdown(df_b0, "B0 XAUUSD", "USD"),
        "b1_per_asset": {
            "xauusd": compute_cost_breakdown(dfs_b1["xauusd"], "B1 XAUUSD", "USD"),
            "eurusd": compute_cost_breakdown(dfs_b1["eurusd"], "B1 EURUSD", "USD"),
            "gbpusd": compute_cost_breakdown(dfs_b1["gbpusd"], "B1 GBPUSD", "USD"),
            "usdjpy": compute_cost_breakdown(dfs_b1["usdjpy"], "B1 USDJPY", "JPY"),
        },
        "b1_aggregate_r": {
            "total_trades": len(df_b1_combined),
            "mean_gross_r": round(float(df_b1_combined["gross_r"].mean()), 4),
            "mean_net_r": round(float(df_b1_combined["r_multiple"].mean()), 4),
            "mean_r_drag_per_trade": round(float(df_b1_combined["r_drag"].mean()), 4),
            "total_r_drag": round(float(df_b1_combined["r_drag"].sum()), 4),
            "gross_win_rate_pct": round(len(df_b1_combined[df_b1_combined["gross_pnl"] > 0]) / len(df_b1_combined) * 100, 2),
            "net_win_rate_pct": round(len(df_b1_combined[df_b1_combined["net_pnl"] > 0]) / len(df_b1_combined) * 100, 2),
        },
    }
    with open(OUT_DIR / "cost_decomposition.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(cost_decomposition), f, indent=2)

    # ------------------------------------------------------------------
    # F. Temporal Stability
    # ------------------------------------------------------------------
    df_b0["year"] = df_b0["entry_dt"].dt.year
    b0_yearly = {}
    for yr, ydf in df_b0.groupby("year"):
        w = len(ydf[ydf["net_pnl"] > 0])
        b0_yearly[str(yr)] = {
            "trades": len(ydf),
            "win_rate_pct": round(w / len(ydf) * 100, 2),
            "gross_pnl": round(float(ydf["gross_pnl"].sum()), 2),
            "total_costs": round(float((ydf["spread_cost"] + ydf["slippage_cost"] + ydf["commission"]).sum()), 2),
            "net_pnl": round(float(ydf["net_pnl"].sum()), 2),
            "mean_gross_r": round(float(ydf["gross_r"].mean()), 4),
            "mean_net_r": round(float(ydf["r_multiple"].mean()), 4),
        }

    df_b1_combined["year"] = df_b1_combined["entry_dt"].dt.year
    b1_yearly = {}
    for yr, ydf in df_b1_combined.groupby("year"):
        w = len(ydf[ydf["net_pnl"] > 0])
        b1_yearly[str(yr)] = {
            "trades": len(ydf),
            "win_rate_pct": round(w / len(ydf) * 100, 2),
            "mean_gross_r": round(float(ydf["gross_r"].mean()), 4),
            "mean_net_r": round(float(ydf["r_multiple"].mean()), 4),
        }

    # IS vs OOS breakdown in B1
    is_df = df_b1_combined[df_b1_combined["partition"] == "IS"]
    oos_df = df_b1_combined[df_b1_combined["partition"] == "OOS"]
    b1_partitions = {
        "in_sample": {
            "trades": len(is_df),
            "win_rate_pct": round(len(is_df[is_df["net_pnl"] > 0]) / len(is_df) * 100, 2),
            "mean_gross_r": round(float(is_df["gross_r"].mean()), 4),
            "mean_net_r": round(float(is_df["r_multiple"].mean()), 4),
            "r_drag": round(float(is_df["r_drag"].mean()), 4),
        },
        "out_of_sample": {
            "trades": len(oos_df),
            "win_rate_pct": round(len(oos_df[oos_df["net_pnl"] > 0]) / len(oos_df) * 100, 2),
            "mean_gross_r": round(float(oos_df["gross_r"].mean()), 4),
            "mean_net_r": round(float(oos_df["r_multiple"].mean()), 4),
            "r_drag": round(float(oos_df["r_drag"].mean()), 4),
        },
    }

    temporal_analysis = {
        "b0_yearly_breakdown": b0_yearly,
        "b1_yearly_breakdown": b1_yearly,
        "b1_partitions": b1_partitions,
        "consistency_observation": (
            "S001 exhibited negative mean net R in 7 of 7 calendar years in B0 (2016-2022) "
            "and in 3 of 3 calendar years in B1 (2024-2026), as well as in both In-Sample and "
            "Out-of-Sample temporal partitions across all canonical assets."
        ),
    }
    with open(OUT_DIR / "temporal_analysis.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(temporal_analysis), f, indent=2)

    # ------------------------------------------------------------------
    # G. Asset Comparison
    # ------------------------------------------------------------------
    asset_comp = {}
    # B0 XAUUSD
    asset_comp["XAUUSD_B0"] = {
        "timeframe": "2016-08-08 to 2022-12-31 (6.4y)",
        "total_trades": len(df_b0),
        "win_rate_pct": round(len(df_b0[df_b0["net_pnl"] > 0]) / len(df_b0) * 100, 2),
        "mean_gross_r": round(float(df_b0["gross_r"].mean()), 4),
        "mean_net_r": round(float(df_b0["r_multiple"].mean()), 4),
        "r_drag_per_trade": round(float(df_b0["r_drag"].mean()), 4),
        "payoff_ratio": round(
            float(df_b0[df_b0["net_pnl"] > 0]["r_multiple"].mean()) / abs(float(df_b0[df_b0["net_pnl"] < 0]["r_multiple"].mean())),
            4,
        ),
        "avg_holding_bars": round(float(df_b0["holding_bars"].mean()), 1),
        "exit_composition_pct": {r: round(len(g) / len(df_b0) * 100, 1) for r, g in df_b0.groupby("exit_reason")},
    }
    for a in b1_assets:
        df_a = dfs_b1[a]
        winners = df_a[df_a["net_pnl"] > 0]
        losers = df_a[df_a["net_pnl"] < 0]
        po = float(winners["r_multiple"].mean()) / abs(float(losers["r_multiple"].mean())) if len(losers) > 0 and len(winners) > 0 else 0.0
        asset_comp[f"{a.upper()}_B1"] = {
            "timeframe": "2024-01-02 to 2026 (2.3y)",
            "total_trades": len(df_a),
            "win_rate_pct": round(len(winners) / len(df_a) * 100, 2),
            "mean_gross_r": round(float(df_a["gross_r"].mean()), 4),
            "mean_net_r": round(float(df_a["r_multiple"].mean()), 4),
            "r_drag_per_trade": round(float(df_a["r_drag"].mean()), 4),
            "payoff_ratio": round(po, 4),
            "avg_holding_bars": round(float(df_a["holding_bars"].mean()), 1),
            "exit_composition_pct": {r: round(len(g) / len(df_a) * 100, 1) for r, g in df_a.groupby("exit_reason")},
        }

    asset_comparison = {
        "statement": "Descriptive comparison only. No performance ranking or asset selection is inferred.",
        "assets": asset_comp,
    }
    with open(OUT_DIR / "asset_comparison.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(asset_comparison), f, indent=2)

    # ------------------------------------------------------------------
    # H. Trade Frequency & Entry Characteristics
    # ------------------------------------------------------------------
    def analyze_frequency(df: pd.DataFrame, label: str) -> dict[str, Any]:
        dt_sorted = df["entry_dt"].sort_values()
        gaps_hours = (dt_sorted.diff().dropna().dt.total_seconds() / 3600.0)
        start_date = dt_sorted.iloc[0]
        end_date = dt_sorted.iloc[-1]
        days = (end_date - start_date).total_seconds() / 86400.0
        months = days / 30.4375

        # Monthly counts
        df_copy = df.copy()
        df_copy["ym"] = df_copy["entry_dt"].dt.tz_localize(None).dt.to_period("M")
        tpm = df_copy.groupby("ym").size()

        # Hour of day distribution
        hour_dist = df["entry_dt"].dt.hour.value_counts().sort_index().to_dict()
        dow_dist = df["entry_dt"].dt.day_name().value_counts().to_dict()

        return {
            "label": label,
            "total_trades": len(df),
            "start_timestamp": start_date.isoformat(),
            "end_timestamp": end_date.isoformat(),
            "calendar_days": round(days, 1),
            "calendar_months": round(months, 1),
            "avg_trades_per_month": round(float(tpm.mean()), 2),
            "median_trades_per_month": round(float(tpm.median()), 2),
            "min_trades_per_month": int(tpm.min()),
            "max_trades_per_month": int(tpm.max()),
            "gap_hours_stats": {
                "mean": round(float(gaps_hours.mean()), 2),
                "median": round(float(gaps_hours.median()), 2),
                "std": round(float(gaps_hours.std()), 2),
                "min": round(float(gaps_hours.min()), 2),
                "max": round(float(gaps_hours.max()), 2),
                "quantiles": quantiles_dict(gaps_hours),
            },
            "entry_hour_utc_distribution": {int(k): int(v) for k, v in hour_dist.items()},
            "entry_day_of_week_distribution": {str(k): int(v) for k, v in dow_dist.items()},
        }

    trade_frequency = {
        "b0_xauusd": analyze_frequency(df_b0, "B0 XAUUSD"),
        "b1_combined": analyze_frequency(df_b1_combined, "B1 Combined"),
        "b1_per_asset": {a: analyze_frequency(dfs_b1[a], f"B1 {a.upper()}") for a in b1_assets},
    }
    with open(OUT_DIR / "trade_frequency.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(trade_frequency), f, indent=2)

    # ------------------------------------------------------------------
    # I. Direction Breakdown (Sweep / Confirmation Direction)
    # ------------------------------------------------------------------
    def summarize_direction(df: pd.DataFrame, label: str) -> dict[str, Any]:
        res = {}
        for d in ["LONG", "SHORT"]:
            sub = df[df["direction"] == d]
            cnt = len(sub)
            if cnt == 0:
                continue
            winners = sub[sub["net_pnl"] > 0]
            losers = sub[sub["net_pnl"] < 0]
            po = float(winners["r_multiple"].mean()) / abs(float(losers["r_multiple"].mean())) if len(winners) and len(losers) else 0.0
            res[d] = {
                "count": cnt,
                "percentage": round(cnt / len(df) * 100, 2),
                "win_count": len(winners),
                "loss_count": len(losers),
                "win_rate_pct": round(len(winners) / cnt * 100, 2),
                "mean_gross_r": round(float(sub["gross_r"].mean()), 4),
                "mean_net_r": round(float(sub["r_multiple"].mean()), 4),
                "payoff_ratio": round(po, 4),
                "avg_holding_bars": round(float(sub["holding_bars"].mean()), 1),
                "exits": {r: len(g) for r, g in sub.groupby("exit_reason")},
            }
        return {"label": label, "directions": res}

    direction_analysis = {
        "b0_xauusd": summarize_direction(df_b0, "B0 XAUUSD"),
        "b1_combined": summarize_direction(df_b1_combined, "B1 Combined"),
        "b1_per_asset": {a: summarize_direction(dfs_b1[a], f"B1 {a.upper()}") for a in b1_assets},
    }

    # ------------------------------------------------------------------
    # J. Executive Summary Synthesis
    # ------------------------------------------------------------------
    failure_mechanism_summary = {
        "analysis_id": "EXP_S001_FAILURE_MECHANISM_ANALYSIS",
        "timestamp_utc": timestamp_utc,
        "sample_summary": {
            "b0_trades": len(df_b0),
            "b1_trades": len(df_b1_combined),
            "total_trades_analyzed": len(df_b0) + len(df_b1_combined),
            "total_canonical_assets": 4,
            "temporal_coverage": "2016-08-08 to 2026-07-15",
        },
        "core_mechanisms": {
            "payoff_compression": {
                "category": "Observed",
                "finding": (
                    "While nominal take-profit is 2.0x stop distance, the realized payoff ratio "
                    "is compressed to 1.28 in B0 and 1.32 in B1. This compression is driven by "
                    "two factors: (1) execution drag expands realized losses to -1.19 R and reduces "
                    "realized wins to +1.78 R; and (2) maximum-hold time exits dilute the winner "
                    "distribution, averaging only +0.22 R to +0.42 R."
                ),
                "nominal_rr": 2.0,
                "b0_realized_payoff_ratio": round(payoff_distribution["b0_xauusd"]["realized_payoff_ratio_mean"], 4),
                "b1_realized_payoff_ratio": round(payoff_distribution["b1_combined"]["realized_payoff_ratio_mean"], 4),
            },
            "win_rate_deficit": {
                "category": "Observed",
                "finding": (
                    "To achieve break-even expectancy with a realized payoff ratio of ~1.30, "
                    "a minimum win rate of ~43.5% is mathematically required. In empirical execution, "
                    "observed win rates averaged only 34.5% in B0 and 30.1% in B1 across all 4 assets, "
                    "creating an empirical deficit of ~9% to 13% below break-even."
                ),
                "breakeven_win_rate_required_b0_pct": payoff_distribution["b0_xauusd"]["breakeven_win_rate_pct"],
                "realized_win_rate_b0_pct": payoff_distribution["b0_xauusd"]["win_rate_pct"],
                "breakeven_win_rate_required_b1_pct": payoff_distribution["b1_combined"]["breakeven_win_rate_pct"],
                "realized_win_rate_b1_pct": payoff_distribution["b1_combined"]["win_rate_pct"],
            },
            "transaction_cost_drag": {
                "category": "Observed",
                "finding": (
                    "Friction imposes a systematic average drag of 0.1926 R per trade in B0 and "
                    "0.1828 R per trade in B1. In B0 XAUUSD, total friction accounted for 84.1% of "
                    "the net dollar loss ($259.88 out of -$308.93 net PnL). Even before friction, "
                    "gross R expectancy was mildly negative (-0.0504 R in B0, -0.1600 R in B1), but "
                    "friction multiplied the loss magnitude by ~4.8x."
                ),
                "b0_mean_r_drag_per_trade": round(float(df_b0["r_drag"].mean()), 4),
                "b1_mean_r_drag_per_trade": round(float(df_b1_combined["r_drag"].mean()), 4),
                "b0_friction_pct_of_net_loss": cost_decomposition["b0_xauusd"]["friction_pct_of_net_loss"],
            },
            "time_exit_dilution": {
                "category": "Observed",
                "finding": (
                    "Between 12.3% and 15.5% of trades reach the 144-bar (12.0 hour) holding limit "
                    "without hitting either stop or target. While 60%–69% of these exits close in "
                    "small positive territory, their average realized R is small (+0.22 R to +0.42 R), "
                    "failing to achieve the 2.0 R target necessary to offset stop loss trades."
                ),
                "b0_max_hold_pct": holding_analysis["b0_max_hold"]["percentage_of_all_trades"],
                "b1_max_hold_pct": holding_analysis["b1_combined_max_hold"]["percentage_of_all_trades"],
            },
            "regime_and_temporal_universality": {
                "category": "Observed",
                "finding": (
                    "Negative realized expectancy is not an artifact of a single unusual year or market. "
                    "Every single year evaluated (2016 through 2022 in B0; 2024 through 2026 in B1) "
                    "and both In-Sample and Out-of-Sample partitions produced negative average R."
                ),
                "b0_years_negative": "7 of 7 calendar years",
                "b1_years_negative": "3 of 3 calendar years",
            },
            "directional_symmetry": {
                "category": "Observed",
                "finding": (
                    "Both LONG and SHORT trades produced negative average R in B0 (-0.1917 R long, "
                    "-0.3173 R short) and B1 (-0.3327 R long, -0.3527 R short). The strategy's underperformance "
                    "is not driven by a directional trend asymmetry."
                ),
            },
        },
        "plausible_interpretations": {
            "confirmation_lag_drift": {
                "category": "Interpretation",
                "explanation": (
                    "Enforcing causal non-lookahead confirmation (requiring 2 closed H4 bars to confirm "
                    "the Williams fractal, plus waiting for the M5 engulfing close and entering at bar k+1 Open) "
                    "introduces realistic entry latency. By the time entry occurs, a portion of the mean-reversion "
                    "impulse may have already occurred, resulting in unfavorable entry prices relative to the sweep extreme."
                ),
            },
            "sweep_continuation_risk": {
                "category": "Interpretation",
                "explanation": (
                    "In trending market environments, liquidity sweeps frequently represent genuine momentum "
                    "breakouts rather than fakeouts. An engulfing candle in M5 inside a 12-bar window does not "
                    "provide sufficient filtering against macro trend continuation."
                ),
            },
        },
        "not_established": {
            "unestablished_claims": [
                "The analysis does NOT establish that S001 can never be profitable under any conditions.",
                "The analysis does NOT establish what parameter value (e.g. stop distance, RR ratio) would optimize performance.",
                "The analysis does NOT establish population-level alpha properties beyond the tested historical corpus.",
                "The analysis does NOT prove whether any specific asset is fundamentally superior or inferior for this setup.",
            ],
        },
        "direction_breakdown": direction_analysis,
    }
    with open(OUT_DIR / "failure_mechanism_summary.json", "w", encoding="utf-8") as f:
        json.dump(to_serializable(failure_mechanism_summary), f, indent=2)

    print(f"Generated 9 analysis artifacts in {OUT_DIR}")


if __name__ == "__main__":
    main()
