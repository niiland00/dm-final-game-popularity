"""發售初期指標與後期 Twitch 熱度的描述性比較。"""

import pandas as pd
import plot
from classify_data import CUTOFFS, LABEL_MONTHS
from matplotlib import pyplot as plt
from samples import MIN_STEAM_REVIEWS, quartiles, review_approval

EARLY_MONTHS = range(CUTOFFS["month1"] + 1)


def label_comparison(values: pd.Series, labels: pd.Series) -> dict[str, float]:
    data = pd.DataFrame({"value": values, "label": labels}).dropna()
    result = {
        "spearman": data["value"].rank().corr(data["label"]),
    }
    for positive, name in ((1, "positive"), (0, "negative")):
        group = data.loc[data["label"] == positive, "value"]
        result[f"{name}_games"] = len(group)
        result.update(
            {f"{name}_{key}": value for key, value in quartiles(group).items()}
        )
    return result


def twitch_distributions(panel: pd.DataFrame, labels: pd.Series) -> None:
    listed = panel[panel["in_top200"] == 1]
    early = listed["igdb_id"].isin(labels.index) & listed["month_offset"].isin(
        EARLY_MONTHS
    )
    metrics = [
        ("Streamers", "early_streamers", "實況主數量"),
        ("Peak_viewers", "early_peak_viewers", "最高觀看人數"),
    ]
    for column, name, title in metrics:
        ranked = listed.groupby("month")[column].rank(pct=True)
        rows = listed.loc[early, ["igdb_id", "month_offset"]].assign(value=ranked)
        figure, axis = plt.subplots(figsize=(8, 4.8), layout="constrained")
        positions = []
        box_labels = []
        summaries = []
        for month, group in rows.groupby("month_offset"):
            values = group.set_index("igdb_id")["value"]
            summaries.append(
                {"month_offset": month, **label_comparison(values, labels)}
            )
            for positive in (1, 0):
                measured = values[labels.loc[values.index] == positive].dropna()
                positions.append(measured)
                status = "持續上榜" if positive else "未持續上榜"
                box_labels.append(f"第 {month} 月\n{status}（{len(measured)}）")
        boxes = axis.boxplot(
            positions, tick_labels=box_labels, patch_artist=True, showfliers=False
        )
        for box, color in zip(
            boxes["boxes"], [plot.BLUE, plot.MUTED] * len(EARLY_MONTHS), strict=True
        ):
            box.set_facecolor(color)
            box.set_alpha(0.3)
        axis.set_ylim(0, 1.03)
        axis.yaxis.set_major_formatter(plot.percent)
        axis.set_ylabel("同一日曆月的百分位")
        axis.grid(axis="x", visible=False)
        plot.save_figure(
            figure,
            name,
            f"發售初期的{title}與後期持續上榜",
            "百分位的基準是同一個日曆月、研究資料中有數值的上榜遊戲；每個月各自排名。\n"
            "箱體是第 25 至 75 百分位，括號是各組當月有數值的款數。",
        )
        plot.save_table(pd.DataFrame(summaries), name)


def later_viewers(panel: pd.DataFrame, labels: pd.Series) -> None:
    rows = panel[panel["igdb_id"].isin(labels.index)]
    early = rows[rows["month_offset"].isin(EARLY_MONTHS)]
    opening = early.groupby("igdb_id")["Avg_viewers_share"].max()
    later = rows[rows["month_offset"].isin(LABEL_MONTHS)]
    records = []
    for month, group in later.groupby("month_offset"):
        group = group.set_index("igdb_id")
        observed = group["Avg_viewers_share"]
        upper = observed.where(group["in_top200"] == 1, group["rank200_viewers_share"])
        for method, values in (("listed_only", observed), ("rank200_upper", upper)):
            pair = pd.DataFrame({"early": opening, "later": values}).dropna()
            records.append(
                {
                    "month_offset": month,
                    "method": method,
                    "games": len(pair),
                    "games_at_upper": int(
                        group.loc[pair.index, "in_top200"].eq(0).sum()
                    ),
                    "spearman": pair["early"].rank().corr(pair["later"].rank()),
                }
            )
    plot.save_table(pd.DataFrame(records), "early_later_viewers")


def steam_reviews(panel: pd.DataFrame, games: pd.DataFrame, labels: pd.Series) -> None:
    ids = games.index[games["steam_aligned"] == 1]
    approval = review_approval(panel, ids, EARLY_MONTHS)
    rows = [
        {
            "min_reviews": limit,
            "aligned_games": len(ids),
            "aligned_positives": int(labels.loc[ids].sum()),
            **label_comparison(
                approval.loc[approval["reviews"] >= limit, "approval"], labels
            ),
        }
        for limit in (10, MIN_STEAM_REVIEWS, 50, 100)
    ]
    plot.save_table(pd.DataFrame(rows), "early_steam_approval")
