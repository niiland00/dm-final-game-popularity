"""熱度曲線分群與關聯規則：讀 data/processed/，寫到 results/clustering/、results/rules/。

用法：
    uv run scripts/04_mining/patterns.py
"""

import clustering
import plot
import rules
from samples import read


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    plot.setup("clustering")
    assignments = clustering.run(games, panel)
    plot.setup("rules")
    rules.run(games, assignments)
    print(assignments["group"].value_counts(sort=False).to_string())
    print(f"輸出到 {plot.RESULTS}")


if __name__ == "__main__":
    main()
