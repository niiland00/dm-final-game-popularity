"""分類結果的圖。"""

import matplotlib.pyplot as plt
import pandas as pd
from classify_data import MAIN_THRESHOLD
from plot import AQUA, BLUE, MUTED, ORANGE, percent, save_figure

VERSIONS = {"month1": "第 1 個月結束時預測", "month3": "第 3 個月結束時預測"}
COLORS = {"DecisionTree": AQUA, "RandomForest": BLUE, "NaiveBayes": ORANGE}
BALANCE_STYLES = {"none": ("-", "不處理"), "balanced": ("--", "類別加權")}
TOP_FEATURES = 15


def pr_curves(predictions: pd.DataFrame) -> None:
    figure, axes = plt.subplots(
        1, 2, figsize=(10, 5), sharey=True, layout="constrained"
    )
    for axis, (version, title) in zip(axes, VERSIONS.items(), strict=True):
        rows = predictions[
            (predictions["version"] == version) & (predictions["balance"] == "none")
        ]
        for model, color in COLORS.items():
            one = rows[rows["model"] == model]
            steps = one.groupby("score")["actual"].agg(["sum", "size"])
            steps = steps.sort_index(ascending=False).cumsum()
            recall = steps["sum"] / one["actual"].sum()
            precision = steps["sum"] / steps["size"]
            # 階梯面積就是 metrics.csv 的 average_precision
            axis.step(
                [0, *recall], [precision.iloc[0], *precision], color=color, label=model
            )
        actual = rows[rows["model"] == "DecisionTree"]["actual"]
        axis.axhline(actual.mean(), color=MUTED, linewidth=1, linestyle=":",
                     label="全猜負（正例率）")  # fmt: skip
        if version == "month3":
            rule = predictions[predictions["model"] == "listed_month3"]
            hit = rule["predicted"] == 1
            axis.scatter(
                (hit & (rule["actual"] == 1)).sum() / rule["actual"].sum(),
                rule.loc[hit, "actual"].mean(),
                color="#191919", marker="D", zorder=3, label="第 3 個月在榜就猜正例",
            )  # fmt: skip
        axis.set_title(title, loc="left", fontsize=11)
        axis.set_xlabel("召回率")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1.03)
        axis.xaxis.set_major_formatter(percent)
        axis.yaxis.set_major_formatter(percent)
        # 曲線大多在上半部
        axis.legend(fontsize=9, loc="lower left", bbox_to_anchor=(0, 0.13))
    axes[0].set_ylabel("精確率")
    test = predictions[predictions["model"] == "listed_month3"]["actual"]
    save_figure(
        figure,
        "pr_curves",
        "測試集的精確率與召回率",
        f"測試集 {len(test):,} 款（2021-01 起發售），正例 {int(test.sum())} 款。"
        "正例：相對月份 4–12 至少 6 個月在前 200 名。曲線是不做類別不平衡處理的模型。",
    )


def feature_importance(importances: pd.DataFrame) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(10, 5.6), layout="constrained")
    for axis, (version, title) in zip(axes, VERSIONS.items(), strict=True):
        rows = importances[
            (importances["version"] == version) & (importances["balance"] == "none")
        ]
        rows = rows.head(TOP_FEATURES).iloc[::-1]
        axis.barh(rows["label"], rows["share"], color=BLUE)
        axis.set_title(title, loc="left", fontsize=11)
        axis.set_xlabel("占全部特徵重要度的比例")
        axis.xaxis.set_major_formatter(percent)
        axis.grid(axis="y", visible=False)
    save_figure(
        figure,
        "rf_importance",
        f"RandomForest 最重要的 {TOP_FEATURES} 個特徵",
        "重要度是各特徵帶來的不純度總減少量占比，取訓練資料、門檻 6、不做類別不平衡處理的模型。"
        "這種算法偏好取值多的數值特徵，0/1 的類型與題材會被低估；它表示模型用了什麼，不是因果。",
    )


def threshold_sensitivity(metrics: pd.DataFrame) -> None:
    rows = metrics[metrics["hypes"] == "zero"]
    figure, axes = plt.subplots(
        1, 2, figsize=(12, 4.8), sharey=True, layout="constrained"
    )
    for axis, (version, title) in zip(axes, VERSIONS.items(), strict=True):
        for model, color in COLORS.items():
            for balance, (style, name) in BALANCE_STYLES.items():
                one = rows[
                    (rows["version"] == version)
                    & (rows["model"] == model)
                    & (rows["balance"] == balance)
                ]
                axis.plot(one["threshold"], one["average_precision"], color=color, marker="o",
                          linestyle=style, label=f"{model}（{name}）")  # fmt: skip
        base = rows[rows["model"] == "all_negative"]
        axis.plot(base["threshold"], base["average_precision"], color=MUTED, linestyle=":",
                  marker="o", label="全猜負（正例率）")  # fmt: skip
        if version == "month3":
            rule = rows[rows["model"] == "listed_month3"]
            axis.plot(rule["threshold"], rule["average_precision"], color="#191919", marker="D",
                      label="第 3 個月在榜")  # fmt: skip
        axis.axvline(MAIN_THRESHOLD, color=MUTED, linewidth=0.8, alpha=0.5)
        axis.set_title(title, loc="left", fontsize=11)
        axis.set_xticks(sorted(rows["threshold"].unique()))
        axis.set_xlabel("正例門檻：第 4–12 月至少在榜幾個月")
        axis.set_ylim(0, 1)
    axes[0].set_ylabel("PR 曲線下面積")
    handles, labels = axes[1].get_legend_handles_labels()
    figure.legend(handles, labels, loc="outside center right", fontsize=9)
    positives = rows[rows["model"] == "all_negative"].set_index("threshold")
    counts = "、".join(f"{t}：{n} 款" for t, n in positives["test_positives"].items())
    save_figure(
        figure,
        "threshold_sensitivity",
        "正例門檻 4–8 的 PR 曲線下面積",
        f"測試集 {int(positives['test_games'].iloc[0]):,} 款。各門檻的正例數——{counts}。"
        "直線標出主結果使用的門檻 6。",
    )


def run(metrics: pd.DataFrame, predictions: pd.DataFrame, importances: pd.DataFrame):
    pr_curves(predictions)
    feature_importance(importances)
    threshold_sensitivity(metrics)
