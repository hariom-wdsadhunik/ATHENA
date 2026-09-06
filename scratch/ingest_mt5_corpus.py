"""Batch Ingestion Script for ATHENA v3 Multi-Symbol MT5 Dataset Corpus (Sprint 2 Task 2 Phase 2).

Ingests all 18 available historical MetaTrader 5 market datasets into DatasetRegistryV3:
  - XAUUSD (M1, M5, M15, H1, H4, D1)
  - EURUSD (M1, M5, D1)
  - GBPUSD (M5, M15, H1, H4, D1)
  - USDJPY (M15, H1, H4, D1)
"""

import time
from pathlib import Path

from athena.datasets.service import DatasetService


def main() -> None:
    """Execute batch ingestion of historical MT5 market dataset corpus."""
    base_dir = Path("D:/Athena/datasets")
    service = DatasetService(base_dir=base_dir)

    targets = [
        # XAUUSD (Metals) - Complete 10y History (2016-2026)
        ("metals/XAUUSD/XAUUSD_M1_201608080105_202607151445.csv", "XAUUSD", "1m", "metals"),
        ("metals/XAUUSD/XAUUSD_M5_201608080105_202607151445.csv", "XAUUSD", "5m", "metals"),
        ("metals/XAUUSD/XAUUSD_M15_201608080100_202607151445.csv", "XAUUSD", "15m", "metals"),
        ("metals/XAUUSD/XAUUSD_H1_201608080100_202607151400.csv", "XAUUSD", "1h", "metals"),
        ("metals/XAUUSD/XAUUSD_H4_201608080000_202607151200.csv", "XAUUSD", "4h", "metals"),
        ("metals/XAUUSD/XAUUSD_Daily_201608080000_202607150000.csv", "XAUUSD", "1d", "metals"),
        # EURUSD (Forex) - 2y+ History (2024-2026)
        ("forex/EURUSD/EURUSD_M1_202401020000_202605110847.csv", "EURUSD", "1m", "forex"),
        ("forex/EURUSD/EURUSD_M5_202401020000_202605110845.csv", "EURUSD", "5m", "forex"),
        ("forex/EURUSD/EURUSD_Daily_202401020000_202605110000.csv", "EURUSD", "1d", "forex"),
        # GBPUSD (Forex) - 2y+ History (2024-2026)
        ("forex/GBPUSD/GBPUSD_M5_202401020000_202603272255.csv", "GBPUSD", "5m", "forex"),
        ("forex/GBPUSD/GBPUSD_M15_202401020000_202603272245.csv", "GBPUSD", "15m", "forex"),
        ("forex/GBPUSD/GBPUSD_H1_202401020000_202603272200.csv", "GBPUSD", "1h", "forex"),
        ("forex/GBPUSD/GBPUSD_H4_202401020000_202603272000.csv", "GBPUSD", "4h", "forex"),
        ("forex/GBPUSD/GBPUSD_Daily_202401020000_202603270000.csv", "GBPUSD", "1d", "forex"),
        # USDJPY (Forex) - 2y+ History (2024-2026)
        ("forex/USDJPY/USDJPY_M15_202401020000_202605110845.csv", "USDJPY", "15m", "forex"),
        ("forex/USDJPY/USDJPY_H1_202401020000_202605110800.csv", "USDJPY", "1h", "forex"),
        ("forex/USDJPY/USDJPY_H4_202401020000_202605110800.csv", "USDJPY", "4h", "forex"),
        ("forex/USDJPY/USDJPY_Daily_202401020000_202605110000.csv", "USDJPY", "1d", "forex"),
    ]

    print("=" * 80)
    print(f"ATHENA v3 — Ingesting Multi-Symbol MT5 Dataset Corpus ({len(targets)} datasets)")
    print("=" * 80)

    start_total = time.perf_counter()
    total_bars = 0

    for idx, (rel_path, symbol, timeframe, asset_class) in enumerate(targets, 1):
        src_file = base_dir / rel_path
        if not src_file.is_file():
            print(f"[{idx:02d}/{len(targets)}] ERROR: File not found {src_file}")
            continue

        print(f"[{idx:02d}/{len(targets)}] Importing {symbol} {timeframe.upper()} ({rel_path})...", end=" ", flush=True)
        t0 = time.perf_counter()

        meta = service.import_dataset(
            source_path=src_file,
            symbol=symbol,
            timeframe=timeframe,
            asset_class=asset_class,
            broker="MetaTrader 5",
            timezone="UTC",
            tags=[asset_class, symbol, timeframe],
            notes=f"MT5 Historical Corpus Export ({symbol} {timeframe.upper()})",
        )

        elapsed = time.perf_counter() - t0
        total_bars += meta.rows
        print(f"OK -> ID: {meta.dataset_id} | Rows: {meta.rows:,} | Health: {meta.validation_score:.1f}/100 | Time: {elapsed:.2f}s")

    total_elapsed = time.perf_counter() - start_total
    print("=" * 80)
    print(f"SUCCESS: Ingested {len(targets)} Datasets ({total_bars:,} total market bars) in {total_elapsed:.2f} seconds.")
    print("=" * 80)


if __name__ == "__main__":
    main()
