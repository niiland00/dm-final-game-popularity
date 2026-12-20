"""各分析共用的讀檔與樣本條件。"""

from pathlib import Path

import pandas as pd

PROCESSED = Path(__file__).parents[2] / "data" / "processed"

# 相對月份 0–12
WINDOW_MONTHS = 13


def read(name: str) -> pd.DataFrame:
    path = PROCESSED / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"缺少 {path.name}，先跑 scripts/02_preprocessing/run.py")
    return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)


def fully_observed(games: pd.DataFrame) -> pd.DataFrame:
    """榜單完整涵蓋相對月份 0–12 的遊戲；涵蓋不完整的，在榜月數與高峰會被低估。"""
    return games[games["twitch_months_observed"] == WINDOW_MONTHS]
