"""各份原始資料分別清理。月份一律是 YYYY-MM 字串。"""

import re

import pandas as pd
from mapping import RAW, game_categories, read_twitch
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


def clean_twitch(categories: pd.DataFrame) -> pd.DataFrame:
    raw = read_twitch()
    ids = categories.set_index("Game")["twitch_game_id"]
    games = raw.assign(twitch_game_id=raw["Game"].map(ids)).dropna(
        subset=["twitch_game_id"]
    )
    report("Twitch 只留對得到 IGDB 的分類（列）", len(raw), len(games))
    report(
        "Twitch 分類名稱數",
        raw["Game"].nunique(),
        games["Game"].nunique(),
    )

    # 同一分類同一個月有兩列時（改名、重製版同名）留名次高的一列
    unique = games.sort_values(["Year", "Month", "Rank"]).drop_duplicates(
        ["twitch_game_id", "Year", "Month"]
    )
    report("Twitch 同分類同月份只留一列", len(games), len(unique))

    total = pd.read_csv(RAW / "twitch_global_monthly.csv").rename(
        columns={"year": "Year"}
    )
    merged = unique.merge(
        total[["Year", "Month", "Avg_viewers", "Avg_channels"]],
        on=["Year", "Month"],
        how="left",
        suffixes=("", "_total"),
        validate="many_to_one",
    )
    for column in ("Avg_viewers", "Avg_channels"):
        merged[f"{column}_share"] = merged[column] / merged.pop(f"{column}_total")
    month = merged.pop("Year").astype(str) + "-"
    merged["Month"] = month + merged["Month"].astype(str).str.zfill(2)
    first = ["twitch_game_id", "Game", "Month", "Rank"]
    return merged[first + [c for c in merged.columns if c not in first]]


def column_name(prefix: str, value: str) -> str:
    return f"{prefix}_" + re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def clean_igdb(categories: pd.DataFrame, twitch: pd.DataFrame) -> pd.DataFrame:
    """一個 Twitch 分類一列。"""
    games = categories[categories["twitch_game_id"].isin(twitch["twitch_game_id"])]
    games = games.drop_duplicates("twitch_game_id")
    report("IGDB 一個分類代表一款（名稱 → 遊戲）", len(categories), len(games))
    if games["igdb_id"].duplicated().any():
        raise ValueError("同一款 IGDB 遊戲對到多個 Twitch 分類")

    columns = [
        games[["twitch_game_id", "igdb_id", "name", "game_type"]],
        games[["first_release_date", "steam_appid"]],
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
    features = pd.read_csv(
        RAW / "steam_games.csv",
        encoding="utf-8-sig",
        usecols=["appID", *STEAM_FEATURES],
        dtype={"appID": str},
    )
    report("Steam 只留研究範圍內的遊戲", len(features), len(games))
    result = games.merge(features, on="appID", validate="one_to_one")
    result["release_date"] = result["release_date"].dt.strftime("%Y-%m-%d")
    result["is_free"] = (result["price"] == 0).astype(int)
    return result.sort_values("appID", key=lambda s: s.astype(int))


def clean_steamcharts(steam: pd.DataFrame) -> pd.DataFrame:
    raw = pd.read_csv(RAW / "steamcharts_first_12_months.csv", dtype={"AppID": str})
    games = raw[raw["AppID"].isin(steam["appID"])].copy()
    report("SteamCharts 排除不在範圍內的遊戲", len(raw), len(games))
    first = games["Month1_Avg"].where(games["Month1_Avg"] > 0)
    games["Month3_to_Month1_Avg"] = games["Month3_Avg"] / first
    peaks = [c for c in games.columns if c.endswith("_Peak")]
    games[peaks] = games[peaks].astype("Int64")
    return games.sort_values("AppID", key=lambda s: s.astype(int))


def clean_reviews(steam: pd.DataFrame) -> pd.DataFrame:
    raw = pd.read_csv(RAW / "steam_reviews_monthly.csv", dtype={"AppID": str})
    games = raw[raw["AppID"].isin(steam["appID"])]
    report("Steam 評論排除不在範圍內的遊戲（列）", len(raw), len(games))
    # 檔案裡最晚的月份就是抓取當月；用它而不是今天，重跑結果才不會變
    end = pd.Period(raw["Month"].max(), "M") - 1
    filled = []
    for appid, rows in games.groupby("AppID"):
        months = pd.period_range(rows["Month"].min(), end, freq="M").astype(str)
        full = rows.set_index("Month").reindex(months).rename_axis("Month")
        full = full.reset_index().assign(AppID=appid)
        filled.append(full.fillna(0))
    result = pd.concat(filled)[raw.columns]
    counts = ["Recommendations_Up", "Recommendations_Down"]
    result[counts] = result[counts].astype(int)
    report(f"Steam 評論補 0 到 {end}（列）", len(games), len(result))
    return result.sort_values(["AppID", "Month"])


def clean_all() -> dict[str, pd.DataFrame]:
    categories = game_categories()
    twitch = clean_twitch(categories)
    steam = clean_steam()
    return {
        "twitch": twitch,
        "igdb": clean_igdb(categories, twitch),
        "steam": steam,
        "steamcharts": clean_steamcharts(steam),
        "steam_reviews": clean_reviews(steam),
    }
