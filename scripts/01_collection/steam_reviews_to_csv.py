"""抓 Steam 商店評論圖表的每月好評與負評數，一款遊戲一個月一列。

對象與續抓方式見 per_game.py。沒有評論的月份可能沒有列，抓取當月是未滿一個月的數字。

端點的 l 參數只決定介面語言，不篩評論語言，回傳的是所有語言的合計。

用法：
    uv run scripts/01_collection/steam_reviews_to_csv.py -o data/raw/steam_reviews_monthly.csv
"""

from datetime import UTC, datetime

import requests
from per_game import FetchError, collect, get

URL = (
    "https://store.steampowered.com/appreviewhistogram/{}"
    "?l=english&review_score_preference=0"
)
FIELDS = ["AppID", "Month", "Recommendations_Up", "Recommendations_Down"]


def fetch_rollups(session: requests.Session, appid: str) -> list[dict]:
    resp = get(session, URL.format(appid))
    if resp is None:
        return []
    try:
        body = resp.json()
        results = body["results"]
        rollups = results["rollups"]
    except (ValueError, KeyError, TypeError) as error:
        raise FetchError(appid) from error
    # 有些遊戲（剛發售或已下架）只回傳週彙整，拆不回月份
    if body.get("success") != 1 or (rollups and results["rollup_type"] != "month"):
        raise FetchError(appid)
    return rollups


def to_rows(game, rollups: list[dict]) -> list[dict]:
    return [
        {
            "AppID": game.appID,
            "Month": datetime.fromtimestamp(r["date"], tz=UTC).strftime("%Y-%m"),
            "Recommendations_Up": r["recommendations_up"],
            "Recommendations_Down": r["recommendations_down"],
        }
        for r in rollups
    ]


if __name__ == "__main__":
    collect("Steam 每月評論數 → CSV", FIELDS, fetch_rollups, to_rows)
