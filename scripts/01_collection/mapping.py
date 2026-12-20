"""Twitch 名稱 → 分類編號 → IGDB 遊戲的對應。抓取選樣與前處理共用。

人工核對的 twitch_igdb_overrides.csv 優先於分類編號的對應：
- from_month、until_month（含頭尾，可留空）用在同一個名稱先後指不同遊戲的情況。
- twitch_game_id 是這款遊戲在 Twitch 實際的分類編號，以 Helix 查證；查不到就留空。
  IGDB 記的編號有不少是舊的或記反的，不能拿來填。
- release_date 是修正過的發售日（有搶先體驗的遊戲填開始搶先體驗那天），只用於
  Twitch 的月份對齊；release_date_source 是查證來源。一款遊戲只填在一列。
- steam_release_date 是 steam_appid 這款在 Steam 上開始搶先體驗的日期，取代
  Steam 資料集的正式版日期；搶先體驗不在 Steam 上的遊戲不填。
- release_date 早於 STUDY_START 的遊戲自動排除，不必另外填原因。
- exclude_reason 有值代表這款遊戲整個排除，只用在延續舊作、不算新遊戲的情況。
"""

import io
import re
import unicodedata
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parents[2] / "data" / "raw"
OVERRIDES = Path(__file__).parent / "twitch_igdb_overrides.csv"
STUDY_START = "2016-01-01"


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


def read_table(path: Path) -> pd.DataFrame:
    """讀本專案寫出的對照表。遊戲名稱可能是 NA、None，只有空欄位才算缺值。"""
    return pd.read_csv(
        path, encoding="utf-8-sig", dtype=str, keep_default_na=False, na_values=[""]
    )


def read_igdb() -> pd.DataFrame:
    return pd.read_csv(
        RAW / "igdb_games_2016_2023.csv", encoding="utf-8-sig", dtype=str
    )


def read_steam(columns: list[str]) -> pd.DataFrame:
    """讀 Steam 資料集的指定欄位，外加字串型別的 appID。"""
    return pd.read_csv(
        RAW / "steam_games.csv",
        encoding="utf-8-sig",
        usecols=["appID", *columns],
        dtype={"appID": str},
    )


def steam_release_dates() -> pd.Series:
    """appid → 對照表指定的 Steam 對齊日。"""
    rows = read_table(OVERRIDES).dropna(subset=["steam_release_date"])
    return rows.set_index("steam_appid", verify_integrity=True)["steam_release_date"]


def month_key(rows: pd.DataFrame) -> pd.Series:
    """榜單的 Year、Month 欄位組成 YYYY-MM。"""
    return rows["Year"].astype(str) + "-" + rows["Month"].astype(str).str.zfill(2)


def add_platform_share(rows: pd.DataFrame) -> pd.DataFrame:
    """榜單列加上 Avg_viewers_share、Avg_channels_share：除以平台同月總量。"""
    total = pd.read_csv(RAW / "twitch_global_monthly.csv").rename(
        columns={"year": "Year"}
    )
    merged = rows.merge(
        total[["Year", "Month", "Avg_viewers", "Avg_channels"]],
        on=["Year", "Month"],
        how="left",
        suffixes=("", "_total"),
        validate="many_to_one",
    )
    for column in ("Avg_viewers", "Avg_channels"):
        merged[f"{column}_share"] = merged[column] / merged.pop(f"{column}_total")
    return merged


def category_games(igdb: pd.DataFrame) -> pd.Series:
    """分類編號 → igdb_id。一個分類對到多筆時取 Main Game，其次最早發售。"""
    ranked = (
        igdb.assign(
            twitch_game_id=igdb["twitch_game_id"].str.split("|"),
            not_main=igdb["game_type"] != "Main Game",
            order=igdb["igdb_id"].astype(int),
        )
        .explode("twitch_game_id")
        .dropna(subset=["twitch_game_id"])
        .sort_values(["not_main", "first_release_date", "order"])
        .drop_duplicates("twitch_game_id")
    )
    return ranked.set_index("twitch_game_id")["igdb_id"]


def match_twitch() -> pd.DataFrame:
    """對得到 IGDB 遊戲的 Twitch 榜單列，加上 twitch_game_id 與 igdb_id。

    igdb_id 才是一款遊戲的識別；有些遊戲沒有 twitch_game_id，有些兩款共用一個。
    """
    igdb = read_igdb()
    categories = read_table(RAW / "twitch_categories.csv")
    rows = read_twitch().dropna(subset=["Game"])
    rows["twitch_game_id"] = rows["Game"].map(
        categories.set_index("Game")["twitch_game_id"]
    )
    rows["igdb_id"] = rows["twitch_game_id"].map(category_games(igdb))

    month = month_key(rows)
    overrides = read_table(OVERRIDES).fillna("")
    for override in overrides.itertuples():
        hit = (rows["Game"] == override.Game) & month.between(
            override.from_month or "0000-00", override.until_month or "9999-99"
        )
        if not hit.any():
            raise ValueError(f"對照表沒有命中任何榜單資料：{override.Game}")
        rows.loc[hit, "igdb_id"] = override.igdb_id
        rows.loc[hit, "twitch_game_id"] = override.twitch_game_id or None
    continued = overrides["exclude_reason"] != ""
    too_old = overrides["release_date"].between("0", STUDY_START, inclusive="left")
    if (continued & too_old).any():
        names = overrides.loc[continued & too_old, "Game"].tolist()
        raise ValueError(
            f"早於研究起點的遊戲由發售日排除，不填 exclude_reason：{names}"
        )
    excluded = overrides.loc[continued | too_old, "igdb_id"]
    return rows[rows["igdb_id"].notna() & ~rows["igdb_id"].isin(excluded)]


def matched_games(rows: pd.DataFrame) -> pd.DataFrame:
    """match_twitch() 用到的 IGDB 遊戲，一款一列。

    twitch_game_id 是這款的分類編號；twitch_release_date 是 Twitch 對齊用的發售日。
    """
    ids = rows.groupby("igdb_id")["twitch_game_id"].first()
    games = read_igdb().drop(columns="twitch_game_id")
    games = games.merge(ids.reset_index(), on="igdb_id", validate="one_to_one")

    fixed = read_table(OVERRIDES).dropna(subset=["release_date"])
    fixed = fixed.set_index("igdb_id", verify_integrity=True)["release_date"]
    games["twitch_release_date"] = (
        games["igdb_id"].map(fixed).fillna(games["first_release_date"])
    )
    return games
