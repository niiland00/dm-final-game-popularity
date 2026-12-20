"""Twitch 熱度曲線、原始指標相關、熱門與話題性、曲線特徵分布。"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from plot import (
    BLUE,
    MUTED,
    ORANGE,
    percent,
    plain,
    save_figure,
    save_table,
    share_ticks,
)
from samples import WINDOW_MONTHS, fully_observed

# igdb_id → 挑選的曲線類型，理由寫在 README
EXAMPLES = {
    1905: "持續成長",
    126459: "長期維持高檔",
    119133: "單機大作：首月高、快速下降",
    119313: "爆紅後快速退燒",
    134101: "年度運動系列",
    132516: "小團隊遊戲意外爆紅",
}
METRICS = {
    "Hours_watched": "觀看時數",
    "Avg_viewers": "平均觀看人數",
    "Peak_viewers": "最高觀看人數",
    "Hours_streamed": "實況時數",
    "Avg_channels": "平均頻道數",
    "Peak_channels": "最高頻道數",
    "Streamers": "實況主數",
    "Avg_viewer_ratio": "每台平均觀眾",
}


def average_curve(panel: pd.DataFrame, *, channels: bool = False) -> None:
    stem = "twitch_channels_curve" if channels else "twitch_curve"
    label = "頻道占比" if channels else "觀眾占比"
    metric = "Avg_channels_share" if channels else "Avg_viewers_share"
    by_month = panel.groupby("month_offset")
    share = by_month[metric]
    table = pd.DataFrame(
        {
            "games_listed": share.count(),
            "games_covered": by_month["in_top200"].count(),
            "listed_ratio": by_month["in_top200"].mean(),
            "share_p25": share.quantile(0.25),
            "share_median": share.median(),
            "share_p75": share.quantile(0.75),
        }
    ).reset_index()
    if not channels:
        table["rank200_share_median"] = (
            by_month["rank200_viewers_share"].median().values
        )
    save_table(table, stem)

    figure, (top, bottom) = plt.subplots(
        2, 1, figsize=(9, 6.6), sharex=True, height_ratios=[2.3, 1],
        layout="constrained",
    )  # fmt: skip
    x = table["month_offset"]
    top.fill_between(x, table["share_p25"], table["share_p75"], color=BLUE, alpha=0.18,
                     linewidth=0, label="四分位範圍")  # fmt: skip
    top.plot(x, table["share_median"], color=BLUE, marker="o", label="中位數")
    if not channels:
        top.plot(x, table["rank200_share_median"], color=MUTED, linewidth=1.2,
                 linestyle="--", label="第 200 名的占比（在榜下限）")  # fmt: skip
    top.set_yscale("log")
    share_ticks(top.yaxis, [0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01])
    top.set_ylabel(f"{label}（對數尺度）")
    top.set_title(f"在榜遊戲的{label}", loc="left", fontsize=11)
    top.legend()
    bottom.bar(x, table["listed_ratio"], color=MUTED, width=0.6)
    bottom.yaxis.set_major_formatter(percent)
    bottom.set_ylim(0, 1)
    bottom.set_ylabel("在榜比例")
    bottom.set_title("同一個月有多少遊戲在榜", loc="left", fontsize=11)
    bottom.set_xticks(x)
    bottom.set_xlabel("相對發售月的月數（0 為發售當月）")
    listed = table.set_index("month_offset")["listed_ratio"]
    note = (
        "平均頻道數占比用來近似直播時數占比。未取整的平均頻道數乘上當月時數可換算直播時數。\n"
        "來源平均數只有整數精度，頻道數低時誤差較明顯。平均頻道數記為 0 的月份仍可能有直播時數。\n"
        "占比分布只用觀眾量前 200 名的遊戲，落榜月份的直播時數未知。"
        "在榜比例的分母是榜單涵蓋該月的遊戲。"
        if channels
        else "占比＝平均觀看人數 ÷ Twitch 全平台同月平均觀看人數。中位數與四分位只算該月在前 200 名的遊戲，"
        "不在榜的月份沒有數字、不當成 0；因此第 2 個月以後的曲線描述的是留在榜上的少數遊戲。\n"
        "虛線是當月第 200 名占比的中位數，在榜遊戲的數字不會低於當月的這個下限。"
        "在榜比例的分母是榜單涵蓋該月的遊戲。"
    )
    save_figure(
        figure,
        stem,
        f"在榜比例：發售當月 {listed[0]:.0%}，第 2 個月 {listed[2]:.0%}",
        note,
    )


def example_curves(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    names = games.set_index("igdb_id")["name"]
    rows = panel[panel["igdb_id"].isin(EXAMPLES)]
    columns = ["igdb_id", "name", "month_offset", "in_top200", "Avg_viewers_share"]
    save_table(rows[columns], "twitch_examples")

    figure, axes = plt.subplots(
        3, 2, figsize=(9, 8), sharex=True, sharey=True, layout="constrained"
    )
    for axis, (igdb_id, kind) in zip(axes.flat, EXAMPLES.items(), strict=True):
        game = rows[rows["igdb_id"] == igdb_id].sort_values("month_offset")
        # NaN 讓折線在不在榜的月份中斷
        axis.plot(game["month_offset"], game["Avg_viewers_share"], color=BLUE,
                  marker="o", markersize=5)  # fmt: skip
        axis.set_title(f"{names[igdb_id]}\n{kind}", loc="left", fontsize=11)
        axis.set_yscale("log")
        axis.yaxis.set_major_formatter(percent)
        axis.yaxis.set_minor_formatter(plt.NullFormatter())
        axis.set_xticks(range(-3, 13, 3))
    figure.supxlabel("相對發售月的月數", color=MUTED, fontsize=11)
    figure.supylabel("觀眾占比（對數尺度）", color=MUTED, fontsize=11)
    save_figure(
        figure,
        "twitch_examples",
        "六款代表遊戲的熱度曲線",
        "六張子圖共用縱軸。沒有點的月份是不在前 200 名，不是 0。",
    )


def correlation(panel: pd.DataFrame) -> None:
    listed = panel[panel["in_top200"] == 1]
    matrix = listed[list(METRICS)].rank().corr()
    table = matrix.rename_axis("metric").reset_index()
    table.insert(1, "game_months", len(listed))
    save_table(table, "twitch_metric_correlation")

    figure, axis = plt.subplots(figsize=(8.4, 7), layout="constrained")
    cmap = LinearSegmentedColormap.from_list(
        "diverging", ["#dc3c3d", "#efefef", "#1757ac"]
    )
    image = axis.imshow(matrix, cmap=cmap, vmin=-1, vmax=1)
    labels = list(METRICS.values())
    axis.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    axis.set_yticks(range(len(labels)), labels)
    axis.grid(False)
    for (row, column), value in np.ndenumerate(matrix.to_numpy()):
        color = "white" if abs(value) > 0.55 else "#191919"
        axis.text(column, row, f"{value:.2f}", ha="center", va="center", color=color)
    # 分隔觀眾量、供給量、集中度三組
    for edge in (2.5, 6.5):
        axis.axhline(edge, color="white", linewidth=5)
        axis.axvline(edge, color="white", linewidth=5)
    figure.colorbar(image, ax=axis, shrink=0.7, label="Spearman 相關係數")
    save_figure(
        figure,
        "twitch_metric_correlation",
        f"觀眾量與供給量相關 {matrix.loc['Avg_viewers', 'Avg_channels']:.2f}，"
        f"每台平均觀眾與觀眾量 {matrix.loc['Avg_viewers', 'Avg_viewer_ratio']:.2f}",
        f"樣本：相對月份 -3 到 12 且在榜的 {len(listed):,} 個遊戲月，使用原始值。"
        "白線分組：觀眾量（前 3 項）、供給量（中間 4 項）、集中度（每台平均觀眾）。"
        "未取整的平均觀看人數與平均頻道數乘上當月時數，可換算觀看與直播時數。"
        "兩對相關四捨五入均為 1.00，來源平均數精度會影響實際換算。",
    )


def popularity_scatter(panel: pd.DataFrame) -> None:
    listed = panel[(panel["month_offset"] >= 0) & (panel["in_top200"] == 1)]
    shares = ["Avg_viewers_share", "Avg_channels_share"]
    points = listed.groupby(["igdb_id", "name"])[shares].median().reset_index()
    concentrated = points[shares[0]] >= points[shares[1]]
    points["type"] = np.where(
        concentrated, "每台觀眾高於平台平均", "每台觀眾低於平台平均"
    )
    save_table(points, "twitch_viewers_vs_channels")

    figure, axis = plt.subplots(figsize=(8.4, 7), layout="constrained")
    for mask, color, label in (
        (concentrated, BLUE, "每台觀眾高於平台平均"),
        (~concentrated, ORANGE, "每台觀眾低於平台平均"),
    ):
        axis.scatter(points.loc[mask, shares[1]], points.loc[mask, shares[0]], s=14,
                     color=color, alpha=0.65, linewidths=0,
                     label=f"{label}（{mask.sum()} 款）")  # fmt: skip
    low, high = points[shares].min().min(), points[shares].max().max()
    axis.plot([low, high], [low, high], color=MUTED, linewidth=1, linestyle="--",
              label="觀眾占比＝頻道數占比")  # fmt: skip
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.xaxis.set_major_formatter(percent)
    axis.set_xlabel("實況台數占比（平均頻道數占全平台比例，對數尺度）")
    share_ticks(axis.yaxis, [0.0002, 0.0005, 0.001, 0.01, 0.1])
    axis.set_ylabel("觀眾占比（對數尺度）")
    axis.legend(loc="upper left", fontsize=10)
    save_figure(
        figure,
        "twitch_viewers_vs_channels",
        f"{concentrated.mean():.0%} 的上榜遊戲每台觀眾高於全平台平均",
        f"一點一款遊戲（{len(points):,} 款），兩個占比各取在榜月份（相對月份 0–12）的中位數再比大小。\n"
        "虛線上方是觀眾占比不低於頻道數占比。前 200 名依觀眾數排名，頻道數相同時觀眾多的遊戲較容易上榜，"
        "所以高於平均的比例偏高。每台觀眾是所有頻道的平均，無法分辨觀眾集中在幾個大台，還是各台都偏多。",
    )


def curve_features(games: pd.DataFrame) -> None:
    full = fully_observed(games)
    peak = full["twitch_peak_month"].dropna().astype(int)
    months = full["twitch_months_in_top200"]
    ratio = full["twitch_share_month3_to_month1"].dropna()
    summary = [
        ("peak_month", len(peak), peak),
        ("months_in_top200", len(months), months),
        ("share_month3_to_month1", len(ratio), ratio),
    ]
    save_table(
        pd.DataFrame(
            [
                {
                    "feature": name,
                    "games": count,
                    "p25": values.quantile(0.25),
                    "median": values.median(),
                    "p75": values.quantile(0.75),
                }
                for name, count, values in summary
            ]
        ),
        "twitch_curve_features",
    )
    counts = pd.DataFrame({"value": range(WINDOW_MONTHS + 1)})
    counts["peak_month_games"] = (
        counts["value"].map(peak.value_counts()).fillna(0).astype(int)
    )
    counts["months_in_top200_games"] = (
        counts["value"].map(months.value_counts()).fillna(0).astype(int)
    )
    save_table(counts, "twitch_feature_counts")

    for name, column, last, title, xlabel, note in (
        ("twitch_peak_month", "peak_month_games", 12,
         f"{(peak == 0).mean():.0%} 的遊戲高峰在發售當月",
         "觀眾占比最高的相對月份",
         f"樣本：榜單完整涵蓋 0–12 個月、且期間進過前 200 名的 {len(peak):,} 款。"),
        ("twitch_months_listed", "months_in_top200_games", 13,
         f"{(months <= 1).mean():.0%} 的遊戲在榜不超過 1 個月",
         "相對月份 0–12 中在榜的月數",
         f"樣本：榜單完整涵蓋 0–12 個月的 {len(months):,} 款。0 個月代表只在這段期間以外進過前 200 名。"),
    ):  # fmt: skip
        figure, axis = plt.subplots(figsize=(8.4, 4.4), layout="constrained")
        rows = counts[counts["value"] <= last]
        bars = axis.bar(rows["value"], rows[column], color=BLUE, width=0.7)
        axis.bar_label(bars, fontsize=9, color=MUTED)
        axis.set_xticks(rows["value"])
        axis.set_xlabel(xlabel)
        axis.set_ylabel("遊戲數")
        axis.grid(axis="x", visible=False)
        save_figure(figure, name, title, note)

    figure, axis = plt.subplots(figsize=(8.4, 4.4), layout="constrained")
    bins = np.logspace(np.log10(ratio.min()), np.log10(ratio.max()), 36)
    axis.hist(ratio, bins=bins, color=BLUE, edgecolor="white")
    axis.set_xscale("log")
    axis.xaxis.set_major_formatter(plain)
    axis.axvline(1, color=MUTED, linewidth=1, linestyle="--")
    axis.axvline(ratio.median(), color=ORANGE, linewidth=2)
    top = axis.get_ylim()[1]
    axis.text(
        ratio.median() * 0.92,
        top * 0.95,
        f"中位數 {ratio.median():.2f}",
        ha="right",
        va="top",
    )
    axis.text(1.08, top * 0.95, "1＝持平", ha="left", va="top", color=MUTED)
    axis.set_xlabel("第 3 個月觀眾占比 ÷ 第 1 個月觀眾占比（對數尺度）")
    axis.set_ylabel("遊戲數")
    save_figure(
        figure,
        "twitch_month3_to_month1",
        f"到第 3 個月，{(ratio < 1).mean():.0%} 的遊戲占比低於第 1 個月",
        f"樣本：第 1、3 個月都在榜的 {len(ratio):,} 款；中途掉出榜的遊戲沒有比值，"
        "所以實際的衰退比圖上嚴重。",
    )


def run(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    average_curve(panel)
    average_curve(panel, channels=True)
    example_curves(games, panel)
    correlation(panel)
    popularity_scatter(panel)
    curve_features(games)
