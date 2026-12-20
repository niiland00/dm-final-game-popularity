"""描述分析（研究目的 1–5）：讀 data/processed/，圖與摘要數字寫到 results/describe/。

用法：
    uv run scripts/04_mining/describe.py
"""

import igdb_describe
import plot
import steam_describe
import twitch_describe
from samples import read


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    plot.setup("describe")
    twitch_describe.run(games, panel)
    igdb_describe.run(games, panel)
    steam_describe.run(games, panel)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
