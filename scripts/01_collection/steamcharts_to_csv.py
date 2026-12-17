"""從 SteamCharts 抓遊戲發售後前三個完整日曆月的在線人數。

對象是 2016–2023 年在 Steam 發售，且曾進入 Twitch 每月前 200 名的遊戲：
Twitch 與 IGDB 以正規化後的遊戲名稱對應，再用 IGDB 的 steam_appid 接到 Steam。

可中斷後重跑，已寫入的遊戲會跳過。SteamCharts 有些頁面會固定回傳伺服器錯誤，
這些遊戲不寫入，結束時列出，重跑時會再試。

用法：
    uv run scripts/01_collection/steamcharts_to_csv.py -o data/raw/steamcharts_first_3_months.csv
"""

import argparse
import csv
import html
import re
import sys
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).parents[2] / "data" / "raw"
INTERVAL = 1.0  # 每秒最多一個請求，避免造成對方負擔
MONTHS = 3
MAX_FAILURES_IN_A_ROW = 10  # 連續失敗這麼多款就檢查網站是否故障
HEALTH_CHECK_APPID = "730"  # Counter-Strike 2，一定有資料
FIELDS = ["AppID", "Game_Name", "Release_Date"] + [
    f"Month{i}_{kind}" for i in range(1, MONTHS + 1) for kind in ("Avg", "Peak")
]
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.DOTALL)


class FetchError(Exception):
    pass


def title_key(title: str) -> str:
    text = unicodedata.normalize("NFKD", title).casefold()
    return "".join(c for c in text if c.isalnum())


def select_games() -> pd.DataFrame:
    twitch = pd.read_csv(RAW / "twitch_top_games_monthly.csv", encoding="cp1252")
    igdb = pd.read_csv(
        RAW / "igdb_games_2016_2023.csv",
        encoding="utf-8-sig",
        usecols=["name", "steam_appid"],
        dtype=str,
    ).dropna()
    steam = pd.read_csv(
        RAW / "steam_games.csv",
        encoding="utf-8-sig",
        usecols=["appID", "name", "release_date"],
        dtype=str,
    )
    keys = set(twitch["Game"].dropna().map(title_key)) - {""}
    matched = igdb[igdb["name"].map(title_key).isin(keys)]
    appids = set(matched["steam_appid"].str.split("|").explode())

    games = steam[steam["appID"].isin(appids)].copy()
    games["release_date"] = pd.to_datetime(games["release_date"], format="mixed")
    return games[games["release_date"].dt.year.between(2016, 2023)]


def fetch_months(session: requests.Session, appid: str) -> dict[pd.Period, tuple]:
    """回傳 {月份: (平均, 最高)}；SteamCharts 沒有這款遊戲時回傳空 dict。"""
    for wait in (INTERVAL, 3):
        time.sleep(wait)
        try:
            resp = session.get(f"https://steamcharts.com/app/{appid}", timeout=30)
        except (requests.ConnectionError, requests.Timeout):
            continue
        if resp.status_code == 404:
            return {}
        if resp.status_code == 429 or resp.status_code >= 500:
            continue
        resp.raise_for_status()
        months = {}
        for row in ROW.findall(resp.text):
            cells = [html.unescape(c).strip() for c in CELL.findall(row)]
            if len(cells) == 5 and re.fullmatch(r"[A-Z][a-z]+ \d{4}", cells[0]):
                months[pd.Period(pd.to_datetime(cells[0], format="%B %Y"), "M")] = (
                    cells[1].replace(",", ""),
                    cells[4].replace(",", ""),
                )
        return months
    raise FetchError(appid)


def first_full_month(released: pd.Timestamp) -> pd.Period:
    month = released.to_period("M")
    return month if released.day == 1 else month + 1


def main() -> None:
    parser = argparse.ArgumentParser(description="SteamCharts 發售後三個月 → CSV")
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, help="只抓前幾款，測試用")
    args = parser.parse_args()
    # 遊戲名稱有 ® 這類字元，中文 Windows 的 cp950 輸出不了
    sys.stdout.reconfigure(errors="replace")

    games = select_games().head(args.limit)
    done = set()
    if args.output.exists():
        done = set(pd.read_csv(args.output, dtype=str)["AppID"])
    print(f"對象 {len(games)} 款，已完成 {len(done)} 款", flush=True)

    failed = []
    failures_in_a_row = 0
    session = requests.Session()
    with args.output.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if not done:
            writer.writeheader()
        for game in games.itertuples():
            if game.appID in done:
                continue
            try:
                months = fetch_months(session, game.appID)
            except FetchError:
                failed.append(f"{game.appID} {game.name}")
                failures_in_a_row += 1
                if failures_in_a_row >= MAX_FAILURES_IN_A_ROW:
                    try:
                        fetch_months(session, HEALTH_CHECK_APPID)
                    except FetchError:
                        sys.exit("SteamCharts 目前無法使用，晚點重跑會接著抓")
                    failures_in_a_row = 0
                continue
            failures_in_a_row = 0
            row = {
                "AppID": game.appID,
                "Game_Name": game.name,
                "Release_Date": game.release_date.date().isoformat(),
            }
            start = first_full_month(game.release_date)
            for i in range(MONTHS):
                avg, peak = months.get(start + i, ("", ""))
                row[f"Month{i + 1}_Avg"] = avg
                row[f"Month{i + 1}_Peak"] = peak
            writer.writerow(row)
            f.flush()
    print(f"完成 → {args.output}")
    if failed:
        print(f"{len(failed)} 款抓取失敗：", *failed, sep="\n  ")


if __name__ == "__main__":
    main()
