"""用 Twitch Helix API 把 Twitch 每月遊戲榜的遊戲名稱換成分類編號。

Helix 回傳的是分類現在的名稱，改過名的分類用舊名也查得到，但回傳結果對不回
查詢的名稱，所以批次查詢後對不上的名稱要逐一再查。查不到的名稱編號留空。

金鑰見 twitch_auth.py。

用法：
    uv run scripts/01_collection/twitch_categories_to_csv.py -o data/raw/twitch_categories.csv
"""

import argparse
import time
from itertools import batched

import pandas as pd
import requests
from mapping import name_key, read_twitch
from twitch_auth import app_session

URL = "https://api.twitch.tv/helix/games"
BATCH = 100  # Helix 一次最多 100 個 name


def lookup(session: requests.Session, names: tuple[str, ...]) -> list[dict]:
    for attempt in range(5):
        resp = session.get(URL, params=[("name", n) for n in names], timeout=30)
        if resp.status_code != 429:
            resp.raise_for_status()
            return resp.json()["data"]
        time.sleep(2**attempt)
    raise RuntimeError("Twitch Helix 持續回傳 429")


def main() -> None:
    parser = argparse.ArgumentParser(description="Twitch 分類編號 → CSV")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()

    names = sorted(read_twitch()["Game"].dropna().unique())
    session = app_session()
    found = {
        name_key(category["name"]): category
        for batch in batched(names, BATCH)
        for category in lookup(session, batch)
    }
    rows = []
    for name in names:
        category = found.get(name_key(name))
        if category is None:
            matches = lookup(session, (name,))
            if len(matches) > 1:
                raise RuntimeError(f"Helix 對一個名稱回傳多個分類：{name}")
            category = matches[0] if matches else {}
        rows.append((name, category.get("id"), category.get("name")))

    result = pd.DataFrame(rows, columns=["Game", "twitch_game_id", "twitch_name"])
    # utf-8-sig：Excel 開啟不會亂碼
    result.to_csv(args.output, index=False, encoding="utf-8-sig")
    missing = int(result["twitch_game_id"].isna().sum())
    print(f"完成：{len(result)} 個名稱，{missing} 個查不到 → {args.output}")


if __name__ == "__main__":
    main()
