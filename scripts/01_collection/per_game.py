"""逐款向網站抓 Steam 遊戲資料的共用部分：選樣、限速、續抓與失敗處理。

對象是 2016–2023 年在 Steam 發售，且曾進入 Twitch 每月前 200 名的遊戲：
Twitch 與 IGDB 的對應見 mapping.py，再用 IGDB 的 steam_appid 接到 Steam。

可中斷後重跑，已寫入的遊戲會跳過。抓取失敗的遊戲不寫入，結束時列出，重跑時會再試。
"""

import argparse
import csv
import io
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from mapping import match_twitch, matched_games, read_steam, steam_release_dates

INTERVAL = 1.0  # 每秒最多一個請求，避免造成對方負擔
MAX_FAILURES_IN_A_ROW = 10  # 連續失敗這麼多款就檢查網站是否故障
HEALTH_CHECK_APPID = "730"  # Counter-Strike 2，一定有資料


class FetchError(Exception):
    pass


def select_games() -> pd.DataFrame:
    """研究範圍內的 Steam 遊戲。release_date 是對齊用的日期：有搶先體驗的是開始日。"""
    games = matched_games(match_twitch())
    appids = set(games["steam_appid"].dropna().str.split("|").explode())
    steam = read_steam(["name", "release_date"])
    games = steam[steam["appID"].isin(appids)].copy()
    released = pd.to_datetime(games["release_date"], format="mixed")
    fixed = pd.to_datetime(games["appID"].map(steam_release_dates()))
    games["release_date"] = fixed.fillna(released)
    return games[games["release_date"].dt.year.between(2016, 2023)]


def get(session: requests.Session, url: str) -> requests.Response | None:
    """限速並短暫重試。網站沒有這個頁面時回傳 None。"""
    for wait in (INTERVAL, 3):
        time.sleep(wait)
        try:
            resp = session.get(url, timeout=30)
        except (requests.ConnectionError, requests.Timeout):
            continue
        if resp.status_code == 404:
            return None
        if resp.status_code == 429 or resp.status_code >= 500:
            continue
        resp.raise_for_status()
        return resp
    raise FetchError(url)


def drop_partial_line(path: Path) -> None:
    """寫入途中程序被強制結束會留下半行；不清掉會被當成已完成，下一列也會接在後面。"""
    if path.exists():
        with path.open("rb+") as f:
            f.truncate(f.read().rfind(b"\n") + 1)


def drop_outdated(path: Path, games: pd.DataFrame) -> None:
    """刪掉依舊發售日抓的列，讓續抓時重抓。

    Release_Date 欄決定各月份的欄位對到哪個日曆月，發售日改了整列都要重算。
    """
    rows = pd.read_csv(path, dtype=str, keep_default_na=False)
    current = rows["AppID"].map(
        games.set_index("appID")["release_date"].dt.strftime("%Y-%m-%d")
    )
    outdated = current.notna() & (current != rows["Release_Date"])
    if outdated.any():
        print(f"發售日有變，重抓 {outdated.sum()} 款", flush=True)
        part = path.with_suffix(".part")
        rows[~outdated].to_csv(part, index=False, lineterminator="\r\n")
        part.replace(path)


def collect(
    description: str,
    fields: list[str],
    fetch: Callable[[requests.Session, str], Any],
    to_rows: Callable[[Any, Any], list[dict]],
) -> None:
    """命令列進入點。

    fetch(session, appid) 抓一款遊戲，抓不到時丟 FetchError；
    to_rows(game, 抓到的內容) 轉成要寫入的列。fields 的第一欄必須是 AppID。
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, help="只抓前幾款，測試用")
    args = parser.parse_args()
    # 遊戲名稱有 ® 這類字元，中文 Windows 的 cp950 輸出不了
    sys.stdout.reconfigure(errors="replace")

    games = select_games().head(args.limit)
    drop_partial_line(args.output)
    started = args.output.exists() and args.output.stat().st_size > 0
    if started and "Release_Date" in fields:
        drop_outdated(args.output, games)
    done = set()
    if started:
        done = set(pd.read_csv(args.output, dtype=str)["AppID"])
    print(f"對象 {len(games)} 款，已完成 {len(done)} 款", flush=True)

    failed = []
    failures_in_a_row = 0
    session = requests.Session()
    with args.output.open("a", newline="", encoding="utf-8") as f:

        def write(rows: list[dict], header: bool = False) -> None:
            # 一款遊戲的所有列一次寫出，中斷時才不會只留下一部分而被當成已完成
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=fields)
            if header:
                writer.writeheader()
            writer.writerows(rows)
            f.write(buffer.getvalue())
            f.flush()

        if not started:
            write([], header=True)
        for game in games.itertuples():
            if game.appID in done:
                continue
            try:
                data = fetch(session, game.appID)
            except FetchError:
                failed.append(f"{game.appID} {game.name}")
                failures_in_a_row += 1
                if failures_in_a_row >= MAX_FAILURES_IN_A_ROW:
                    try:
                        fetch(session, HEALTH_CHECK_APPID)
                    except FetchError:
                        sys.exit("網站目前無法使用，晚點重跑會接著抓")
                    failures_in_a_row = 0
                continue
            failures_in_a_row = 0
            write(to_rows(game, data))
    print(f"完成 → {args.output}")
    if failed:
        print(f"{len(failed)} 款抓取失敗：", *failed, sep="\n  ")
