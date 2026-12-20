"""描述分析（研究目的 1–5）：讀 data/processed/，圖與摘要數字寫到 results/describe/。

用法：
    uv run scripts/04_mining/describe.py
"""

from pathlib import Path

import igdb_describe
import pandas as pd
import plot
import steam_describe
import twitch_describe

PROCESSED = Path(__file__).parents[2] / "data" / "processed"


def read(name: str) -> pd.DataFrame:
    path = PROCESSED / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"缺少 {path.name}，先跑 scripts/02_preprocessing/run.py")
    return pd.read_csv(path, encoding="utf-8-sig", low_memory=False)


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    plot.setup()
    twitch_describe.run(games, panel)
    igdb_describe.run(games, panel)
    steam_describe.run(games, panel)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
