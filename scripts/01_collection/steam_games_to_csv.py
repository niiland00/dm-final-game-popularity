"""把公開的 Steam Games Dataset 轉成提案欄位的 CSV。

固定用 2026-02-02 發布的 124,146 款版本。不含完整介紹與評論文字，
那兩欄會讓檔案超過 GitHub 單檔 100 MB 的上限。

用法：
    uv run scripts/01_collection/steam_games_to_csv.py -o data/raw/steam_games.csv
    uv run scripts/01_collection/steam_games_to_csv.py --source 已下載.parquet -o data/raw/steam_games.csv
"""

import argparse

import pandas as pd

SOURCE = (
    "https://huggingface.co/datasets/FronkonGames/steam-games-dataset/resolve/"
    "29f6c55467db79c3401aa1ec5fc0c811effd6898/data/train-00000-of-00001.parquet"
)
COLUMNS = [
    "appID",
    "name",
    "release_date",
    "genres",
    "categories",
    "tags",
    "estimated_owners",
    "peak_ccu",
    "positive",
    "negative",
    "recommendations",
    "user_score",
    "metacritic_score",
    "score_rank",
    "average_playtime_forever",
    "median_playtime_forever",
    "price",
    "required_age",
    "dlc_count",
    "achievements",
    "supported_languages",
    "developers",
    "publishers",
    "windows",
    "mac",
    "linux",
    "short_description",
]


def to_cell(value: object) -> object:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, list):
        return "|".join(map(str, value))
    if isinstance(value, str):
        return " ".join(value.split())
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Steam Games Dataset → CSV")
    parser.add_argument("--source", default=SOURCE, help="parquet 的網址或本機路徑")
    parser.add_argument("-o", "--output", default="steam_games.csv")
    args = parser.parse_args()

    games = pd.read_parquet(args.source, columns=COLUMNS)[COLUMNS]
    for column in games.columns:
        if not pd.api.types.is_numeric_dtype(games[column]):
            games[column] = games[column].map(to_cell)
    # utf-8-sig：Excel 開啟不會亂碼
    games.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"完成：{len(games)} 款遊戲 → {args.output}")


if __name__ == "__main__":
    main()
