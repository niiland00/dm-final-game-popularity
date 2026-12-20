"""用 SteamCharts 在線人數與 Steam 評論數驗證 Twitch 熱度，只用 steam_aligned 的遊戲。"""

import matplotlib.pyplot as plt
import pandas as pd
from igdb_describe import GENRES, MIN_GAMES, MODES, THEMES
from plot import AQUA, BLUE, ORANGE, percent, save_figure, save_table
from samples import MIN_STEAM_REVIEWS, fully_observed, quartiles, read, review_approval

SERIES = {
    "twitch": ("Twitch 觀眾占比", BLUE),
    "players": ("Steam 平均在線人數", ORANGE),
    "reviews": ("Steam 每月評論數", AQUA),
}
MONTHS = range(1, 13)


def monthly_values(panel: pd.DataFrame) -> pd.DataFrame:
    """第 1–12 個月三個指標都有值的遊戲月，且該遊戲第 1 個月三者皆大於 0。"""
    rows = panel[panel["month_offset"].isin(MONTHS)]
    rows = rows.assign(
        twitch=rows["Avg_viewers_share"],
        players=rows["steam_avg_players"],
        reviews=rows["reviews_up"] + rows["reviews_down"],
    )
    rows = rows[["igdb_id", "month_offset", *SERIES]].dropna()
    base = rows[rows["month_offset"] == 1].set_index("igdb_id")[list(SERIES)]
    base = base[(base > 0).all(axis=1)]
    rows = rows[rows["igdb_id"].isin(base.index)].copy()
    for key in SERIES:
        rows[key] = rows[key] / rows["igdb_id"].map(base[key])
    return rows


def overlay(rows: pd.DataFrame, name: str, title: str, note: str) -> pd.DataFrame:
    grouped = rows.groupby("month_offset")[list(SERIES)]
    medians = grouped.median()
    table = medians.add_suffix("_median")
    table.insert(0, "games", grouped.size())
    table = table.reset_index()

    figure, axis = plt.subplots(figsize=(8.8, 5), layout="constrained")
    for key, (label, color) in SERIES.items():
        axis.plot(medians.index, medians[key], color=color, marker="o", label=label)
    axis.yaxis.set_major_formatter(percent)
    axis.set_ylim(0)
    axis.set_xticks(
        table["month_offset"],
        [f"{r.month_offset}\n{r.games}" for r in table.itertuples()],
    )
    axis.set_xlabel("相對發售月的月數（下排是該月款數）")
    axis.set_ylabel("相對第 1 個月的比例（中位數）")
    axis.legend()
    save_figure(figure, name, title, note)
    return table


def steam_only(panel: pd.DataFrame) -> pd.DataFrame:
    """不限 Twitch 在榜，兩個 Steam 指標各自相對第 1 個月的中位數，作為對照。"""
    rows = panel[panel["month_offset"].isin(MONTHS)]
    values = {
        "players": rows["steam_avg_players"],
        "reviews": rows["reviews_up"] + rows["reviews_down"],
    }
    columns = {}
    for key, value in values.items():
        wide = rows.assign(value=value).pivot(
            index="igdb_id", columns="month_offset", values="value"
        )
        ratio = wide.div(wide[1].where(wide[1] > 0), axis=0)
        columns[f"{key}_median"] = ratio.median()
        columns[f"{key}_games"] = ratio.count()
    return pd.DataFrame(columns).rename_axis("month_offset").reset_index()


def average_curves(panel: pd.DataFrame) -> None:
    rows = monthly_values(panel)
    complete = rows.groupby("igdb_id").size() == len(MONTHS)
    balanced = rows[rows["igdb_id"].isin(complete[complete].index)]
    every = steam_only(panel)
    note = (
        "每款遊戲各指標先除以自己第 1 個月的值，再逐月取中位數。SteamCharts 多數遊戲沒有第 0 個月，"
        "所以基準用第 1 個月。三條線都只算當月仍在 Twitch 前 200 名、且三個指標都有值的遊戲月。"
    )
    last = rows[rows["month_offset"] == 12][list(SERIES)].median()
    every_last = every.set_index("month_offset").loc[12]
    middle = balanced.groupby("month_offset")[list(SERIES)].median().loc[4:11]
    games = balanced["igdb_id"].nunique()
    baseline = (
        f"不加在榜條件時，第 12 個月在線人數是 {every_last['players_median']:.0%}"
        f"（{every_last['players_games']:.0f} 款）、評論數是 {every_last['reviews_median']:.0%}"
        f"（{every_last['reviews_games']:.0f} 款）。"
    )

    def span(key: str) -> str:
        return f"{middle[key].min():.0%}–{middle[key].max():.0%}"

    tables = [
        overlay(
            rows,
            "steam_curves",
            f"仍在榜的遊戲，第 12 個月：Twitch {last['twitch']:.0%}、"
            f"評論 {last['reviews']:.0%}、在線 {last['players']:.0%}",
            note + "每個月的遊戲組成不同。" + baseline,
        ).assign(sample="available_months"),
        overlay(
            balanced,
            "steam_curves_balanced",
            f"固定 {games} 款，第 4–11 個月：在線 {span('players')}，Twitch {span('twitch')}",
            note
            + f"只用第 1–12 個月全部有值的 {games} 款，是長期留在 Twitch 榜上的遊戲。"
            + baseline,
        ).assign(sample="all_12_months"),
    ]
    save_table(pd.concat(tables), "steam_curves")
    save_table(every, "steam_curves_unconditional")


def peak_timing(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    """Twitch 與 Steam 高峰先後。

    這份資料回答不了先後，所以只輸出摘要數字，說明原因，不畫圖。
    """
    true_peak = games.set_index("igdb_id")["twitch_peak_month"]
    rows = []
    for igdb_id, game in panel.groupby("igdb_id"):
        players = game.dropna(subset=["steam_avg_players"])
        players = players.set_index("steam_month")["steam_avg_players"]
        covered = game.dropna(subset=["in_top200"]).set_index("month")
        window = players.index.intersection(covered.index)
        share = covered.loc[window, "Avg_viewers_share"].dropna()
        # 少於 11 個月代表 SteamCharts 有缺月，高峰可能落在缺的月份
        if len(window) < 11 or share.empty:
            continue
        # 同值取較早的月份
        twitch = pd.Period(share.sort_index().idxmax(), "M")
        steam = pd.Period(players[window].sort_index().idxmax(), "M")
        start = pd.Period(min(window), "M")
        rows.append(
            {
                "diff": (twitch - steam).n,
                "both_first": twitch == start and steam == start,
                "listed_months": len(share),
                "peak_at_release": true_peak[igdb_id] == 0,
            }
        )
    table = pd.DataFrame(rows)
    month0 = panel[panel["month_offset"] == 0]["steam_avg_players"].count()
    summary = {
        "aligned_games": len(games),
        "aligned_games_with_steam_month0": month0,
        "games": len(table),
        "earlier": (table["diff"] < 0).mean(),
        "same": (table["diff"] == 0).mean(),
        "later": (table["diff"] > 0).mean(),
        "twitch_peak_at_release": table["peak_at_release"].mean(),
        "both_peak_first_month": table["both_first"].mean(),
        "twitch_listed_once": (table["listed_months"] == 1).mean(),
    }
    for months in (2, 3):
        subset = table[table["listed_months"] >= months]
        summary[f"games_listed_{months}plus"] = len(subset)
        summary[f"same_listed_{months}plus"] = (subset["diff"] == 0).mean()
        summary[f"both_first_listed_{months}plus"] = subset["both_first"].mean()
    save_table(pd.DataFrame([summary]), "steam_peak_timing_summary")


def retention(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    players = panel.pivot(
        index="igdb_id", columns="month_offset", values="steam_avg_players"
    )
    ratio = (players[12] / players[1].where(players[1] > 0)).rename("retention")
    rows = fully_observed(games).join(ratio, on="igdb_id")
    rows = rows.dropna(subset=["retention"])
    months = rows["twitch_months_in_top200"]
    rho = rows[["twitch_months_in_top200", "retention"]].rank().corr().iloc[0, 1]

    bins = [-1, 0, 1, 2, 3, 6, 12, 13]
    labels = ["0", "1", "2", "3", "4–6", "7–12", "13"]
    grouped = rows.groupby(pd.cut(months, bins, labels=labels), observed=False)[
        "retention"
    ]
    table = pd.DataFrame(
        {"games": grouped.size(), "p25": grouped.quantile(0.25),
         "median": grouped.median(), "p75": grouped.quantile(0.75)}
    ).rename_axis("months_in_top200").reset_index()  # fmt: skip
    save_table(table, "steam_retention_by_months")
    save_table(pd.DataFrame([{"games": len(rows), "spearman": rho}]), "steam_retention")

    figure, axis = plt.subplots(figsize=(8.8, 5), layout="constrained")
    x = range(len(table))
    axis.vlines(
        x,
        table["p25"],
        table["p75"],
        color=BLUE,
        alpha=0.3,
        linewidth=7,
        label="四分位範圍",
    )
    axis.scatter(x, table["median"], color=BLUE, s=55, zorder=3, label="中位數")
    axis.set_xticks(
        x, [f"{r.months_in_top200}\n{r.games} 款" for r in table.itertuples()]
    )
    axis.yaxis.set_major_formatter(percent)
    axis.set_ylim(0)
    axis.set_xlabel("Twitch 在榜月數（相對月份 0–12）")
    axis.set_ylabel("Steam 第 12 個月 ÷ 第 1 個月在線人數")
    axis.legend()
    axis.grid(axis="x", visible=False)
    save_figure(
        figure,
        "steam_retention",
        f"Twitch 在榜月數與 Steam 玩家留存（Spearman {rho:.2f}）",
        f"樣本 {len(rows)} 款：第 1、12 個月都有在線人數，且 Twitch 榜單完整涵蓋 0–12 個月。"
        "相關係數用未分組的月數計算。這是相關，不代表直播造成留存。",
    )


def player_preferences(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    games = games.set_index("igdb_id")
    approval = review_approval(panel, games.index, range(12))
    approval = approval["approval"].where(approval["reviews"] >= MIN_STEAM_REVIEWS)
    steamcharts = read("steamcharts_clean").set_index("AppID")
    first_months = steamcharts[["Month1_Avg", "Month2_Avg", "Month3_Avg"]].dropna()
    players = games["steam_appid"].map(first_months.median(axis=1))
    measures = {"review_approval": approval, "avg_players": players}
    categories = [("all", "all", "全體", games.index)]
    for kind, labels in (("genre", GENRES), ("theme", THEMES), ("mode", MODES)):
        for key, name in labels.items():
            ids = games.index[games[f"{kind}_{key}"] == 1]
            categories.append((kind, key, name, ids))
    rows = []
    for metric, values in measures.items():
        overall = values.median()
        for kind, key, name, ids in categories:
            group = values.reindex(ids).dropna()
            rows.append(
                {
                    "metric": metric,
                    "kind": kind,
                    "category": key,
                    "label": name,
                    "aligned_games": len(ids),
                    "games": len(group),
                    "meets_min_games": int(len(group) >= MIN_GAMES),
                    "overall_median": overall,
                    **quartiles(group),
                }
            )
    save_table(pd.DataFrame(rows), "steam_player_preferences")


def run(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    games = games[games["steam_aligned"] == 1]
    panel = panel[panel["igdb_id"].isin(games["igdb_id"])]
    average_curves(panel)
    peak_timing(games, panel)
    retention(games, panel)
    player_preferences(games, panel)
