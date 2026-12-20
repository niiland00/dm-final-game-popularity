"""Twitch 名稱 → 分類編號 → IGDB 遊戲的對應。抓取選樣與前處理共用。"""

import io
import re
import unicodedata
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parents[2] / "data" / "raw"


def read_twitch(path: Path = RAW / "twitch_top_games_monthly.csv") -> pd.DataFrame:
    """讀 Twitch 每月遊戲榜。

    檔案混用兩種編碼：多數列是 UTF-8，少數列是 cp1252，整檔指定任一種都會讀錯名稱。
    另有部分名稱把非 ASCII 字元寫成 <U+00E9> 這樣的跳脫文字，一併還原。
    """

    def decode(line: bytes) -> str:
        try:
            return line.decode("utf-8")
        except UnicodeDecodeError:
            return line.decode("cp1252")

    text = "".join(map(decode, path.read_bytes().splitlines(keepends=True)))
    text = re.sub(r"<U\+([0-9A-F]{4})>", lambda m: chr(int(m[1], 16)), text)
    return pd.read_csv(io.StringIO(text), keep_default_na=False, na_values=[""])


def name_key(name: str) -> str:
    """Helix 比對名稱時不分大小寫與重音符號，其他字元要完全相同。"""
    text = unicodedata.normalize("NFKD", name)
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def game_categories() -> pd.DataFrame:
    """對得到 IGDB 遊戲的 Twitch 名稱，一個名稱一列，附該分類代表的 IGDB 資料。

    多個名稱可能屬於同一個分類。一個分類對到多筆 IGDB 時取 Main Game，其次最早發售。
    """
    igdb = pd.read_csv(
        RAW / "igdb_games_2016_2023.csv", encoding="utf-8-sig", dtype=str
    )
    igdb = (
        igdb.assign(
            twitch_game_id=igdb["twitch_game_id"].str.split("|"),
            not_main=igdb["game_type"] != "Main Game",
            order=igdb["igdb_id"].astype(int),
        )
        .explode("twitch_game_id")
        .dropna(subset=["twitch_game_id"])
        .sort_values(["not_main", "first_release_date", "order"])
        .drop_duplicates("twitch_game_id")
        .drop(columns=["not_main", "order"])
    )
    categories = pd.read_csv(
        RAW / "twitch_categories.csv",
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
        na_values=[""],
    )
    return categories.merge(igdb, on="twitch_game_id")
