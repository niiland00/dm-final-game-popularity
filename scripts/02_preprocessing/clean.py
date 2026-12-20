"""各份原始資料分別清理。月份一律是 YYYY-MM 字串。"""

import re

import pandas as pd
from mapping import (
    RAW,
    add_platform_share,
    match_twitch,
    matched_games,
    month_key,
    read_steam,
    read_twitch,
)
from per_game import select_games

# 一個 IGDB 欄位拆成多個 0/1 欄位時的前綴
MULTI_VALUE = {
    "genres": "genre",
    "themes": "theme",
    "game_modes": "mode",
    "player_perspectives": "perspective",
}
IGDB_NUMBERS = [
    "hypes",
    "rating",
    "rating_count",
    "aggregated_rating",
    "aggregated_rating_count",
    "total_rating",
    "total_rating_count",
]
# 不含評論數、擁有人數、peak_ccu、遊玩時間：抓取當下的累計值
STEAM_FEATURES = [
    "genres",
    "categories",
    "price",
    "metacritic_score",
    "required_age",
    "dlc_count",
    "achievements",
    "supported_languages",
    "developers",
    "publishers",
    "windows",
    "mac",
    "linux",
]


def report(step: str, before: int, after: int) -> None:
    print(f"{step}：{before} → {after}")


def clean_twitch(games: pd.DataFrame) -> pd.DataFrame:
    """games 是 match_twitch() 的結果。"""
    raw = read_twitch()
    report("Twitch 只留對得到 IGDB 的分類（列）", len(raw), len(games))
    report("Twitch 分類名稱數", raw["Game"].nunique(), games["Game"].nunique())

    # 同一款同一個月有兩列時（改名、同名的兩個分類）留名次高的一列
    unique = games.sort_values(["Year", "Month", "Rank"]).drop_duplicates(
        ["igdb_id", "Year", "Month"]
    )
    report("Twitch 同款同月份只留一列", len(games), len(unique))

    merged = add_platform_share(unique)
    merged["Month"] = month_key(merged)
    merged = merged.drop(columns="Year")
    first = ["igdb_id", "twitch_game_id", "Game", "Month", "Rank"]
    return merged[first + [c for c in merged.columns if c not in first]]


def column_name(prefix: str, value: str) -> str:
    return f"{prefix}_" + re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def clean_igdb(games: pd.DataFrame) -> pd.DataFrame:
    """一款遊戲一列。"""
    columns = [
        games[["twitch_game_id", "igdb_id", "name", "game_type"]],
        games[["first_release_date", "twitch_release_date", "steam_appid"]],
        games[IGDB_NUMBERS].apply(pd.to_numeric).convert_dtypes(),
        games["franchises"].notna().astype(int).rename("is_series"),
    ]
    for source, prefix in MULTI_VALUE.items():
        flags = games[source].str.get_dummies("|")
        columns.append(flags.rename(columns=lambda v, p=prefix: column_name(p, v)))
    result = pd.concat(columns, axis=1)
    return result.sort_values("igdb_id", key=lambda s: s.astype(int))


def clean_steam() -> pd.DataFrame:
    games = select_games()
    features = read_steam(STEAM_FEATURES)
    report("Steam 只留研究範圍內的遊戲", len(features), len(games))
    result = games.merge(features, on="appID", validate="one_to_one")
    result["release_date"] = result["release_date"].dt.strftime("%Y-%m-%d")
    result["is_free"] = (result["price"] == 0).astype(int)
    return result.sort_values("appID", key=lambda s: s.astype(int))


def clean_steamcharts(steam: pd.DataFrame) -> pd.DataFrame:
    raw = pd.read_csv(RAW / "steamcharts_first_12_months.csv", dtype={"AppID": str})
    games = raw[raw["AppID"].isin(steam["appID"])].copy()
    report("SteamCharts 排除不在範圍內的遊戲", len(raw), len(games))
    released = games["AppID"].map(steam.set_index("appID")["release_date"])
    if (games["Release_Date"] != released).any():
        raise ValueError(
            "SteamCharts 原始檔的發售日和目前的不同，重跑 steamcharts_to_csv.py"
        )
    first = games["Month1_Avg"].where(games["Month1_Avg"] > 0)
    games["Month3_to_Month1_Avg"] = games["Month3_Avg"] / first
    peaks = [c for c in games.columns if c.endswith("_Peak")]
    games[peaks] = games[peaks].astype("Int64")
    return games.sort_values("AppID", key=lambda s: s.astype(int))


def clean_reviews(steam: pd.DataFrame) -> pd.DataFrame:
    raw = pd.read_csv(RAW / "steam_reviews_monthly.csv", dtype={"AppID": str})
    games = raw[raw["AppID"].isin(steam["appID"])]
    report("Steam 評論排除不在範圍內的遊戲（列）", len(raw), len(games))
    filled = []
    for appid, rows in games.groupby("AppID"):
        # 原始檔沒記抓取時間，續抓的遊戲各在不同月份抓的。各款最後一個月當作它的
        # 抓取當月（未滿一個月），不納入
        end = pd.Period(rows["Month"].max(), "M") - 1
        months = pd.period_range(rows["Month"].min(), end, freq="M").astype(str)
        full = rows.set_index("Month").reindex(months).rename_axis("Month")
        full = full.reset_index().assign(AppID=appid)
        filled.append(full.fillna(0))
    result = pd.concat(filled)[raw.columns]
    counts = ["Recommendations_Up", "Recommendations_Down"]
    result[counts] = result[counts].astype(int)
    report("Steam 評論各款去掉最後一個月、中間補 0（列）", len(games), len(result))
    return result.sort_values(["AppID", "Month"])


def clean_all() -> dict[str, pd.DataFrame]:
    matched = match_twitch()
    twitch = clean_twitch(matched)
    games = matched_games(matched)
    report("IGDB 對到的遊戲（名稱 → 款）", matched["Game"].nunique(), len(games))
    steam = clean_steam()
    return {
        "twitch": twitch,
        "igdb": clean_igdb(games),
        "steam": steam,
        "steamcharts": clean_steamcharts(steam),
        "steam_reviews": clean_reviews(steam),
    }
