"""從 IGDB API 撈遊戲資料（預設全類型），攤平後輸出成 CSV。

--end 之後才推出正式版、或沒有正式發售日的遊戲，只要搶先體驗在 --end 之前開始，
也會收進來；first_release_date 不含搶先體驗，只看它會整款漏掉。這些遊戲不受
--start 限制，是否早於研究起點由對照表的發售日判斷。
--id 指定的遊戲不論日期都收：付費測試 IGDB 不一定記成 Early Access。

金鑰見 twitch_auth.py。

用法：
    # 全類型、指定發售期間
    uv run scripts/01_collection/igdb_games_to_csv.py --start 2023-01-01 --end 2026-12-01 -o games.csv

    # 全類型、不限發售日（整個 IGDB，數量很大，要跑比較久）
    uv run scripts/01_collection/igdb_games_to_csv.py -o all_games.csv

    # 只要恐怖遊戲（等同舊版）
    uv run scripts/01_collection/igdb_games_to_csv.py --start 2023-01-01 --end 2026-12-01 --theme Horror -o horror_games.csv

篩選之後也能在 CSV 裡做：themes、genres 欄位都是以 | 分隔的名稱，
例如 pandas 用 df[df["themes"].str.contains("Horror")]。
"""

from __future__ import annotations

import argparse
import csv
import itertools
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from twitch_auth import app_session

API_BASE = "https://api.igdb.com/v4"
PAGE_SIZE = 500  # IGDB 每次請求上限 500 筆
MIN_INTERVAL = 0.26  # IGDB 限制每秒 4 個請求，留一點餘裕
EARLY_ACCESS = 3  # release_date_statuses 的 Early Access

GAME_FIELDS = ", ".join(  # noqa: FLY002 一欄一行比單行長字串好維護
    [
        "name",
        "slug",
        "url",
        "first_release_date",
        "release_dates.date",
        "release_dates.status",
        "hypes",
        "rating",
        "rating_count",
        "aggregated_rating",
        "aggregated_rating_count",
        "total_rating",
        "total_rating_count",
        "game_type.type",
        "genres.name",
        "themes.name",
        "game_modes.name",
        "player_perspectives.name",
        "franchises.name",
        "platforms.name",
        "involved_companies.company.name",
        "involved_companies.developer",
        "involved_companies.publisher",
        "external_games.uid",
        "external_games.external_game_source.name",
    ]
)


class IGDBClient:
    def __init__(self) -> None:
        self._session = app_session()
        self._last_call = 0.0

    def query(self, endpoint: str, body: str, retries: int = 5) -> list[dict[str, Any]]:
        for attempt in range(retries):
            wait = MIN_INTERVAL - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            resp = self._session.post(f"{API_BASE}/{endpoint}", data=body, timeout=60)
            self._last_call = time.monotonic()
            if resp.status_code == 429:
                time.sleep(2**attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError(f"IGDB 持續回傳 429：{endpoint}")

    def iter_games(
        self, fields: str, condition: str | None
    ) -> Iterator[list[dict[str, Any]]]:
        """用 id 遞增的方式分頁（keyset pagination），資料量大時比 offset 穩定。"""
        last_id = 0
        total = 0
        while True:
            where = f"id > {last_id}"
            if condition:
                where += f" & ({condition})"
            body = f"fields {fields}; where {where}; sort id asc; limit {PAGE_SIZE};"
            page = self.query("games", body)
            if not page:
                return
            total += len(page)
            print(f"  games: 已取得 {total} 筆（最後 id = {page[-1]['id']}）")
            yield page
            if len(page) < PAGE_SIZE:
                return
            last_id = page[-1]["id"]


def find_id_by_name(client: IGDBClient, endpoint: str, name: str) -> int:
    rows = client.query(endpoint, f'fields id, name; where name = "{name}";')
    if not rows:
        raise RuntimeError(f"IGDB 的 {endpoint} 找不到：{name}")
    return rows[0]["id"]


def _names(items: list[dict[str, Any]] | None, key: str = "name") -> str:
    """把展開後的陣列欄位（例如 genres）轉成以 | 分隔的字串。"""
    if not items:
        return ""
    return "|".join(str(item[key]) for item in items if key in item)


def _external_uid(game: dict[str, Any], source_name: str) -> str:
    uids = [
        str(ext["uid"])
        for ext in game.get("external_games") or []
        if (ext.get("external_game_source") or {}).get("name") == source_name
        and "uid" in ext
    ]
    return "|".join(dict.fromkeys(uids))  # 去重但保留順序


def _companies(game: dict[str, Any], role: str) -> str:
    names = [
        ic["company"]["name"]
        for ic in game.get("involved_companies") or []
        if ic.get(role) and "company" in ic
    ]
    return "|".join(dict.fromkeys(names))


def flatten(game: dict[str, Any]) -> dict[str, Any]:
    ts = game.get("first_release_date")
    return {
        "igdb_id": game["id"],
        "name": game.get("name"),
        "slug": game.get("slug"),
        "url": game.get("url"),
        "game_type": (game.get("game_type") or {}).get("type"),
        "first_release_date": (
            datetime.fromtimestamp(ts, tz=UTC).date().isoformat() if ts else None
        ),
        "first_release_ts": ts,
        "hypes": game.get("hypes"),
        "rating": game.get("rating"),
        "rating_count": game.get("rating_count"),
        "aggregated_rating": game.get("aggregated_rating"),
        "aggregated_rating_count": game.get("aggregated_rating_count"),
        "total_rating": game.get("total_rating"),
        "total_rating_count": game.get("total_rating_count"),
        "genres": _names(game.get("genres")),
        "themes": _names(game.get("themes")),
        "game_modes": _names(game.get("game_modes")),
        "player_perspectives": _names(game.get("player_perspectives")),
        "franchises": _names(game.get("franchises")),
        "platforms": _names(game.get("platforms")),
        "developers": _companies(game, "developer"),
        "publishers": _companies(game, "publisher"),
        "steam_appid": _external_uid(game, "Steam"),
        "twitch_game_id": _external_uid(game, "Twitch"),
    }


def to_unix(date_str: str) -> int:
    return int(datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())


def starts_early_access_before(game: dict[str, Any], end: int) -> bool:
    return any(
        r.get("status") == EARLY_ACCESS and r.get("date", end) < end
        for r in game.get("release_dates") or []
    )


def iter_ids(client: IGDBClient, ids: list[int]) -> Iterator[list[dict[str, Any]]]:
    for batch in itertools.batched(ids, PAGE_SIZE):
        yield from client.iter_games(GAME_FIELDS, f"id = ({','.join(map(str, batch))})")


def category_filters(client: IGDBClient, args: argparse.Namespace) -> list[str]:
    parts: list[str] = []
    if args.theme:
        ids = [find_id_by_name(client, "themes", n) for n in args.theme]
        parts.append(f"themes = ({','.join(map(str, ids))})")
    if args.genre:
        ids = [find_id_by_name(client, "genres", n) for n in args.genre]
        parts.append(f"genres = ({','.join(map(str, ids))})")
    return parts


def iter_selected(
    client: IGDBClient, args: argparse.Namespace
) -> Iterator[list[dict[str, Any]]]:
    filters = category_filters(client, args)
    dates: list[str] = []
    if args.start:
        dates.append(f"first_release_date >= {to_unix(args.start)}")
    if args.end:
        dates.append(f"first_release_date < {to_unix(args.end)}")
    condition = " & ".join(dates + filters) or None
    print(f"篩選條件：{condition or '無（全部遊戲）'}")
    yield from client.iter_games(GAME_FIELDS, condition)

    if args.end:
        yield from iter_later_early_access(client, to_unix(args.end), filters)


def iter_later_early_access(
    client: IGDBClient, end: int, filters: list[str]
) -> Iterator[list[dict[str, Any]]]:
    later = f"(first_release_date = null | first_release_date >= {end})"
    condition = " & ".join([f"release_dates.status = {EARLY_ACCESS}", later, *filters])
    print(f"補收搶先體驗遊戲：{condition}")
    for page in client.iter_games(GAME_FIELDS, condition):
        yield [g for g in page if starts_early_access_before(g, end)]


def main() -> None:
    parser = argparse.ArgumentParser(description="IGDB 遊戲資料 → CSV（預設全類型）")
    parser.add_argument("--start", help="發售日起（含），YYYY-MM-DD；不填則不限")
    parser.add_argument("--end", help="發售日迄（不含），YYYY-MM-DD；不填則不限")
    parser.add_argument(
        "--theme",
        action="append",
        help="只要含此 theme 的遊戲，可重複指定（任一符合即可），例如 --theme Horror",
    )
    parser.add_argument(
        "--genre",
        action="append",
        help="只要含此 genre 的遊戲，可重複指定（任一符合即可）",
    )
    parser.add_argument(
        "--id", type=int, action="append", help="另外一定要收的遊戲 id，可重複指定"
    )
    parser.add_argument("-o", "--output", default="games.csv")
    args = parser.parse_args()

    client = IGDBClient()

    count = steam = twitch = 0
    # 邊抓邊寫，全 IGDB 的量也不會吃光記憶體；中途中斷已寫入的部分仍可用
    with open(
        args.output, "w", newline="", encoding="utf-8-sig"
    ) as f:  # utf-8-sig：Excel 開啟不會亂碼
        writer: csv.DictWriter | None = None
        seen: set[int] = set()
        for page in itertools.chain(
            iter_selected(client, args), iter_ids(client, args.id or [])
        ):
            rows = [flatten(g) for g in page if g["id"] not in seen]
            seen.update(g["id"] for g in page)
            if not rows:
                continue
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                writer.writeheader()
            writer.writerows(rows)
            f.flush()
            count += len(rows)
            steam += sum(1 for r in rows if r["steam_appid"])
            twitch += sum(1 for r in rows if r["twitch_game_id"])

    print(f"完成：{count} 款遊戲 → {args.output}")
    print(f"  有 Steam appid：{steam} 款")
    print(f"  有 Twitch 分類 id：{twitch} 款")


if __name__ == "__main__":
    main()
