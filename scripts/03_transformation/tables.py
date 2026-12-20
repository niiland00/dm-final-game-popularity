"""把清理後的資料合併成 games（一款一列）與 panel_monthly（一款一個月一列）。

相對月份 0 是發售當月。Twitch 以 twitch_release_date（IGDB 首次發售日，對照表可
修正）的月份為 0，SteamCharts 與評論以 Steam 發售月為 0。
"""

import pandas as pd
from mapping import (
    OVERRIDES,
    add_platform_share,
    month_key,
    read_steam,
    read_table,
    read_twitch,
)

OFFSETS = range(-3, 13)
CHART_MONTHS = range(1, 13)
TWITCH_VALUES = [
    "Rank",
    "Hours_watched",
    "Hours_streamed",
    "Peak_viewers",
    "Peak_channels",
    "Streamers",
    "Avg_viewers",
    "Avg_channels",
    "Avg_viewer_ratio",
    "Avg_viewers_share",
    "Avg_channels_share",
]
ID_COLUMNS = ["twitch_game_id", "igdb_id", "steam_appid", "name"]


def pick_steam(igdb: pd.DataFrame, steam: pd.DataFrame) -> pd.Series:
    """每款遊戲代表的 Steam appid：有多個時取評論數最多的，同數取編號小的。

    評論數是抓取當下的累計值，只用來選編號，不放進輸出。
    """
    reviews = read_steam(["positive", "negative"])
    reviews["total"] = reviews["positive"] + reviews["negative"]
    appids = igdb.set_index("igdb_id")["steam_appid"].str.split("|")
    appids = appids.explode().rename("appID").reset_index()
    matched = appids[appids["appID"].isin(steam["appID"])].merge(
        reviews[["appID", "total"]], on="appID"
    )
    matched["order"] = matched["appID"].astype(int)
    first = matched.sort_values(
        ["total", "order"], ascending=[False, True]
    ).drop_duplicates("igdb_id")
    return first.set_index("igdb_id")["appID"]


def rank200() -> pd.DataFrame:
    """每個月第 200 名的觀眾占比。名次含非遊戲分類，所以從原始榜單取。"""
    raw = read_twitch().sort_values("Rank")
    last = raw.drop_duplicates(["Year", "Month"], keep="last")
    merged = add_platform_share(last)
    return pd.DataFrame(
        {
            "month": month_key(merged),
            "rank200_viewers_share": merged["Avg_viewers_share"],
        }
    )


def month_of(release: pd.Series, offset: pd.Series) -> pd.Series:
    months = pd.to_datetime(release).dt.to_period("M")
    return (months + offset).astype(str).where(release.notna())


def chart_months(steamcharts: pd.DataFrame) -> pd.DataFrame:
    """寬表轉成 (appid, 相對月份)。

    Month1 是發售後第一個完整日曆月：1 日發售時就是發售當月（相對月份 0），
    否則是下一個月（相對月份 1）。
    """
    parts = []
    for i in CHART_MONTHS:
        part = steamcharts[["AppID", f"Month{i}_Avg", f"Month{i}_Peak"]]
        part.columns = ["steam_appid", "steam_avg_players", "steam_peak_players"]
        on_first = steamcharts["Release_Date"].str.endswith("-01")
        parts.append(part.assign(month_offset=i - on_first.astype(int)))
    return pd.concat(parts)


def build_panel(cleaned: dict, games: pd.DataFrame) -> pd.DataFrame:
    base = games[[*ID_COLUMNS, "twitch_release_date", "steam_release_date"]]
    panel = base.merge(pd.DataFrame({"month_offset": OFFSETS}), how="cross")
    offset = panel["month_offset"]
    panel["month"] = month_of(panel.pop("twitch_release_date"), offset)
    panel["steam_month"] = month_of(panel.pop("steam_release_date"), offset)

    twitch = cleaned["twitch"].rename(columns={"Month": "month"})
    panel = panel.merge(
        twitch[["igdb_id", "month", *TWITCH_VALUES]],
        on=["igdb_id", "month"],
        how="left",
        validate="many_to_one",
    )
    panel = panel.merge(rank200(), on="month", how="left", validate="many_to_one")
    # Twitch 榜單沒涵蓋的月份無法判斷是否在榜上，留空
    covered = panel["rank200_viewers_share"].notna()
    in_top = panel["Rank"].notna().astype("Int64")
    panel.insert(
        panel.columns.get_loc("Rank"), "in_top200", in_top.where(covered, pd.NA)
    )

    panel = panel.merge(
        chart_months(cleaned["steamcharts"]),
        on=["steam_appid", "month_offset"],
        how="left",
        validate="many_to_one",
    )
    reviews = cleaned["steam_reviews"].rename(
        columns={
            "AppID": "steam_appid",
            "Month": "steam_month",
            "Recommendations_Up": "reviews_up",
            "Recommendations_Down": "reviews_down",
        }
    )
    panel = panel.merge(
        reviews,
        on=["steam_appid", "steam_month"],
        how="left",
        validate="many_to_one",
    )
    integers = [
        *(c for c in TWITCH_VALUES if not c.endswith(("_share", "_ratio"))),
        "steam_peak_players",
        "reviews_up",
        "reviews_down",
    ]
    panel[integers] = panel[integers].astype("Int64")
    return panel


def curve_features(panel: pd.DataFrame) -> pd.DataFrame:
    """發售後 0–12 個月的 Twitch 曲線特徵。"""
    window = panel[panel["month_offset"] >= 0]
    listed = window.dropna(subset=["Avg_viewers_share"])
    # 占比相同時取較早的月份
    peak = listed.sort_values(
        ["Avg_viewers_share", "month_offset"], ascending=[False, True]
    ).drop_duplicates("igdb_id")
    share = window.pivot(
        index="igdb_id", columns="month_offset", values="Avg_viewers_share"
    )
    grouped = window.groupby("igdb_id")
    first = window[window["month_offset"] <= 1].groupby("igdb_id")["in_top200"]
    # 沒上榜要兩個月都在榜單涵蓋範圍內才能確定
    hit = first.sum() > 0
    early = hit.astype("Int64").where(hit | (first.count() == 2), pd.NA)
    return pd.DataFrame(
        {
            "early_top200": early,
            "twitch_peak_month": peak.set_index("igdb_id")["month_offset"],
            "twitch_months_in_top200": grouped["in_top200"].sum(),
            "twitch_months_observed": grouped["in_top200"].count(),
            "twitch_share_month3_to_month1": share[3] / share[1],
        }
    ).astype({"twitch_peak_month": "Int64"})


def unshared(games: pd.DataFrame) -> pd.DataFrame:
    """分類編號應該唯一的那些列。

    前後兩代共用一個 Twitch 分類時（Overwatch 與 Overwatch 2），對照表會把同一個
    編號填給兩款遊戲。
    """
    overrides = read_table(OVERRIDES).dropna(subset=["twitch_game_id"])
    owners = overrides.groupby("twitch_game_id")["igdb_id"].nunique()
    return games[
        games["twitch_game_id"].notna()
        & ~games["twitch_game_id"].isin(owners[owners > 1].index)
    ]


def build_tables(cleaned: dict) -> dict[str, pd.DataFrame]:
    igdb, steam = cleaned["igdb"], cleaned["steam"]
    games = igdb.drop(columns="steam_appid").rename(
        columns={"first_release_date": "igdb_release_date"}
    )
    appids = games["igdb_id"].map(pick_steam(igdb, steam))
    games.insert(2, "steam_appid", appids)
    features = steam.rename(columns={"name": "name_on_steam"}).add_prefix("steam_")
    games = games.merge(
        features.rename(columns={"steam_appID": "steam_appid"}),
        on="steam_appid",
        how="left",
        validate="many_to_one",
    )
    flags = ["steam_is_free", "steam_required_age", "steam_dlc_count"]
    flags += ["steam_achievements", "steam_metacritic_score"]
    flags += ["steam_windows", "steam_mac", "steam_linux"]
    games[flags] = games[flags].astype("Int64")

    release = pd.to_datetime(games["twitch_release_date"])
    steam_release = pd.to_datetime(games["steam_release_date"])
    gap = (steam_release.dt.year - release.dt.year) * 12
    gap += steam_release.dt.month - release.dt.month
    games.insert(
        games.columns.get_loc("twitch_release_date") + 1,
        "steam_release_date",
        games.pop("steam_release_date"),
    )
    games.insert(
        games.columns.get_loc("steam_release_date") + 1,
        "release_gap_months",
        gap.astype("Int64"),
    )
    aligned = (gap.abs() <= 1).astype("Int64").where(gap.notna(), pd.NA)
    games.insert(
        games.columns.get_loc("release_gap_months") + 1, "steam_aligned", aligned
    )

    panel = build_panel(cleaned, games)
    games = games.join(curve_features(panel), on="igdb_id")
    for name, table, key in (
        ("games", unshared(games), ["twitch_game_id"]),
        ("games", games, ["igdb_id"]),
        ("games", games.dropna(subset=["steam_appid"]), ["steam_appid"]),
        ("panel_monthly", panel, ["igdb_id", "month_offset"]),
    ):
        if table.duplicated(key).any():
            raise ValueError(f"{name} 的 {key} 重複")
    print(
        f"games：{len(games)} 款，其中有 Steam 版 {games['steam_appid'].notna().sum()} 款"
    )
    return {"games": games, "panel_monthly": panel}
