"""從 SteamCharts 抓遊戲發售後前 12 個完整日曆月的在線人數。

對象與續抓方式見 per_game.py。SteamCharts 有些頁面會固定回傳伺服器錯誤。

用法：
    uv run scripts/01_collection/steamcharts_to_csv.py -o data/raw/steamcharts_first_12_months.csv
"""

import html
import re

import pandas as pd
import requests
from per_game import collect, get

MONTHS = 12
FIELDS = ["AppID", "Game_Name", "Release_Date"] + [
    f"Month{i}_{kind}" for i in range(1, MONTHS + 1) for kind in ("Avg", "Peak")
]
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.DOTALL)


def fetch_months(session: requests.Session, appid: str) -> dict[pd.Period, tuple]:
    """回傳 {月份: (平均, 最高)}；SteamCharts 沒有這款遊戲時回傳空 dict。"""
    resp = get(session, f"https://steamcharts.com/app/{appid}")
    months = {}
    for row in ROW.findall(resp.text) if resp else []:
        cells = [html.unescape(c).strip() for c in CELL.findall(row)]
        if len(cells) == 5 and re.fullmatch(r"[A-Z][a-z]+ \d{4}", cells[0]):
            months[pd.Period(pd.to_datetime(cells[0], format="%B %Y"), "M")] = (
                cells[1].replace(",", ""),
                cells[4].replace(",", ""),
            )
    return months


def first_full_month(released: pd.Timestamp) -> pd.Period:
    month = released.to_period("M")
    return month if released.day == 1 else month + 1


def to_rows(game, months: dict[pd.Period, tuple]) -> list[dict]:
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
    return [row]


if __name__ == "__main__":
    collect("SteamCharts 發售後 12 個月 → CSV", FIELDS, fetch_months, to_rows)
