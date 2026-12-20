"""各分析共用的讀檔與樣本條件。"""

from pathlib import Path

import pandas as pd

PROCESSED = Path(__file__).parents[2] / "data" / "processed"

# 相對月份 0–12
WINDOW_MONTHS = 13
MIN_STEAM_REVIEWS = 20


def read(name: str) -> pd.DataFrame:
    path = PROCESSED / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"缺少 {path.name}，先跑 scripts/02_preprocessing/run.py")
    return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)


def fully_observed(games: pd.DataFrame) -> pd.DataFrame:
    """榜單完整涵蓋相對月份 0–12 的遊戲；涵蓋不完整的，在榜月數與高峰會被低估。"""
    return games[games["twitch_months_observed"] == WINDOW_MONTHS]


def quartiles(values: pd.Series) -> dict[str, float]:
    p25, median, p75 = values.quantile([0.25, 0.5, 0.75])
    return {"p25": p25, "median": median, "p75": p75}


def review_approval(panel: pd.DataFrame, ids: pd.Index, months: range) -> pd.DataFrame:
    rows = panel[panel["igdb_id"].isin(ids) & panel["month_offset"].isin(months)]
    counts = rows.groupby("igdb_id")[["reviews_up", "reviews_down"]].sum(min_count=1)
    total = counts["reviews_up"] + counts["reviews_down"]
    return pd.DataFrame(
        {"reviews": total, "approval": counts["reviews_up"] / total.where(total > 0)}
    )
