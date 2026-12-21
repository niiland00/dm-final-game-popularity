"""分類結果的圖。"""

import itertools

import matplotlib.pyplot as plt
import pandas as pd
from classify_data import MAIN_THRESHOLD
from classify_models import Fitted
from plot import AQUA, BLUE, INK, MUTED, ORANGE, percent, save_figure, tint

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


def _condition(column: str, label: str, cut: float) -> str:
    """樹裡的切點換回讀者看得懂的單位：觀眾占比取過 log10，頻道數占比是小數。"""
    if column.startswith("log_viewers_share"):
        return f"{label} 不超過 {10**cut:.3%}"
    if column.startswith("channels_share"):
        return f"{label} 不超過 {cut:.2%}"
    return f"{label} 不超過 {cut:.1f}"


def _draw_tree(
    axis, fitted: Fitted, labels: dict[str, str], horizontal: bool = False
) -> None:
    """一棵樹：節點是樣本數與正例比例；加權的樹另標訓練時用的權重。

    horizontal 時根在左、葉在右，葉節點多的樹這樣排版文字才放得下。
    """
    tree, raw = fitted.model, fitted.node_counts
    nodes = tree.tree_
    weighted = tree.class_weight == "balanced"
    weights = nodes.value[:, 0, :] * nodes.weighted_n_node_samples[:, None]
    leaf_order = itertools.count()
    position: dict[int, tuple[float, float]] = {}

    def place(node: int, depth: int) -> float:
        left, right = nodes.children_left[node], nodes.children_right[node]
        if left == -1:
            across = float(next(leaf_order))
        else:
            across = (place(left, depth + 1) + place(right, depth + 1)) / 2
        position[node] = (depth * 2.2, -across) if horizontal else (across, -depth)
        return across

    place(0, 0)
    for node, (x, y) in position.items():
        left, right = nodes.children_left[node], nodes.children_right[node]
        if left == -1:
            continue
        for child, answer in ((left, "是"), (right, "否")):
            cx, cy = position[child]
            axis.plot([x, cx], [y, cy], color=MUTED, linewidth=1, zorder=1)
            axis.text((x + cx) / 2, (y + cy) / 2, answer, ha="center", va="center",
                      fontsize=8, color=MUTED, backgroundcolor="white", zorder=2)  # fmt: skip
    for node, (x, y) in position.items():
        total, positive = raw[node].sum(), raw[node, 1]
        rate = positive / total
        leaf = nodes.children_left[node] == -1
        if leaf:
            head = "預測持續上榜" if weights[node].argmax() == 1 else "預測不持續"
        else:
            column = tree.feature_names_in_[nodes.feature[node]]
            head = _condition(column, labels.get(column, column), nodes.threshold[node])
            # 缺值（該月不在前 200 名）依訓練時決定的方向走，圖上要標出
            head += (
                " 或缺值？" if nodes.missing_go_to_left[node] else "？（缺值走「否」）"
            )
        text = f"{head}\n{int(total):,} 款，正例 {rate:.0%}（{int(positive)}）"
        if weighted:
            text += f"\n權重 {weights[node].sum():.0f}，正例占 {weights[node, 1] / weights[node].sum():.0%}"
        face = tint(BLUE, 0.1 + 0.6 * rate) if leaf else "white"
        axis.text(x, y, text, ha="center", va="center", fontsize=8 if horizontal else 9,
                  color=INK, linespacing=1.5, zorder=3,
                  bbox={"boxstyle": "round,pad=0.4", "facecolor": face,
                        "edgecolor": BLUE if leaf else MUTED, "linewidth": 1})  # fmt: skip
    xs, ys = zip(*position.values(), strict=True)
    margin = (1.3, 0.7) if horizontal else (0.7, 0.6)
    axis.set_xlim(min(xs) - margin[0], max(xs) + margin[0])
    axis.set_ylim(min(ys) - margin[1], max(ys) + margin[1])
    axis.axis("off")


TreeFits = dict[tuple[str, str], tuple[Fitted, dict[str, str]]]


def decision_trees(trees: TreeFits) -> None:
    """決策樹。不加權的由上而下，加權的葉節點多，改由左而右。"""
    figure, axes = plt.subplots(
        1, 2, figsize=(14, 5), width_ratios=[4, 3], layout="constrained"
    )
    for axis, (version, title) in zip(axes, VERSIONS.items(), strict=True):
        fitted, labels = trees[version, "none"]
        _draw_tree(axis, fitted, labels)
        leaves = fitted.model.get_n_leaves()
        axis.set_title(f"{title}（{leaves} 個葉節點）", loc="left", fontsize=11)
    train = trees["month1", "none"][0].node_counts[0]
    save_figure(
        figure,
        "decision_trees",
        "決策樹的切分條件與各節點的正例比例",
        f"訓練集 {int(train.sum())} 款，正例：相對月份 4–12 至少 6 個月在前 200 名。"
        "節點框內是樣本數與其中的正例比例；深色的葉節點正例比例高。"
        "缺值是該月不在前 200 名；缺值依訓練時決定的方向走，已標在條件上，所以節點的款數包含缺值走到這裡的遊戲。"
        "樹以訓練資料 5 折交叉驗證挑出修剪強度，不做類別加權。",
    )  # fmt: skip

    leaf_counts = [
        trees[version, "balanced"][0].model.get_n_leaves() for version in VERSIONS
    ]
    figure, axes = plt.subplots(
        2, 1, figsize=(26, 0.62 * sum(leaf_counts) + 3),
        height_ratios=leaf_counts, layout="constrained",
    )  # fmt: skip
    for axis, (version, title), leaves in zip(
        axes, VERSIONS.items(), leaf_counts, strict=True
    ):
        fitted, labels = trees[version, "balanced"]
        _draw_tree(axis, fitted, labels, horizontal=True)
        axis.set_title(f"{title}（{leaves} 個葉節點）", loc="left", fontsize=12)
    save_figure(
        figure,
        "decision_trees_balanced",
        "類別加權的決策樹",
        f"訓練集 {int(train.sum())} 款。類別加權讓正例與負例在訓練時的總權重相等，"
        f"所以正例每款的權重約是負例的 {train[0] / train[1]:.1f} 倍；節點的「權重」是這個節點裡所有遊戲的權重合計，不是款數，"
        "切分與預測都看加權後的正例占比，因此樹會為了抓出少數正例切得很細。"
        "缺值是該月不在前 200 名，依訓練時決定的方向走，已標在條件上。"
        "樹以訓練資料 5 折交叉驗證挑出修剪強度。",
    )  # fmt: skip


def confusion_matrices(metrics: pd.DataFrame) -> None:
    rows = metrics[
        (metrics["threshold"] == MAIN_THRESHOLD)
        & (metrics["hypes"] == "zero")
        & (metrics["version"] == "month1")
        & (metrics["balance"] == "none")
    ].set_index("model")
    figure, axes = plt.subplots(1, 2, figsize=(9, 4.4), layout="constrained")
    for axis, model in zip(axes, ("RandomForest", "NaiveBayes"), strict=True):
        row = rows.loc[model]
        cells = [[row["tn"], row["fp"]], [row["fn"], row["tp"]]]
        for y, counts in enumerate(cells):
            for x, count in enumerate(counts):
                share = count / sum(counts)
                axis.add_patch(plt.Rectangle((x - 0.5, y - 0.5), 1, 1,
                               facecolor=tint(BLUE if x == y else ORANGE, 0.1 + 0.75 * share),
                               edgecolor="white", linewidth=3))  # fmt: skip
                axis.text(x, y, f"{int(count)}\n該列的 {share:.0%}", ha="center",
                          va="center", fontsize=11, color=INK, linespacing=1.6)  # fmt: skip
        axis.set_xlim(-0.5, 1.5)
        axis.set_ylim(1.5, -0.5)
        axis.set_xticks([0, 1], ["預測不持續", "預測持續上榜"])
        axis.set_yticks([0, 1], ["實際不持續", "實際持續上榜"])
        axis.grid(False)
        axis.tick_params(length=0)
        for spine in axis.spines.values():
            spine.set_visible(False)
        axis.set_title(
            f"{model}　精確率 {row['precision']:.0%}，召回率 {row['recall']:.0%}",
            loc="left", fontsize=11,
        )  # fmt: skip
    save_figure(
        figure,
        "confusion_matrices",
        "第 1 個月版本在測試集的混淆矩陣",
        f"測試集 {int(row['test_games'])} 款，正例 {int(row['test_positives'])} 款。"
        "不做類別加權、正例門檻 6、期待度空值當 0，預測用模型預設的判定"
        "（RandomForest 平均各樹的類別機率後取最大，NaiveBayes 取機率較大的類別）。",
    )


def model_intervals(bootstrap: pd.DataFrame) -> None:
    rows = bootstrap[
        (bootstrap["metric"] == "average_precision") & (bootstrap["balance"] == "none")
    ].set_index(["version", "model"])
    figure, axes = plt.subplots(
        1, 2, figsize=(10, 3.8), sharex=True, layout="constrained"
    )
    base = rows.loc[("any", "all_negative")]
    for axis, (version, title) in zip(axes, VERSIONS.items(), strict=True):
        names = list(COLORS) + (["listed_month3"] if version == "month3" else [])
        labels = {"listed_month3": "第 3 個月在榜就猜正例"}
        for y, name in enumerate(names):
            row = rows.loc[(version, name)]
            color = COLORS.get(name, INK)
            axis.errorbar(row["estimate"], y, xerr=[[row["estimate"] - row["low"]],
                          [row["high"] - row["estimate"]]], fmt="D" if name in labels else "o",
                          color=color, capsize=4, markersize=8)  # fmt: skip
            axis.text(row["high"] + 0.015, y, f"{row['estimate']:.3f}", va="center",
                      fontsize=9, color=MUTED)  # fmt: skip
        axis.axvspan(base["low"], base["high"], color=MUTED, alpha=0.15, linewidth=0)
        axis.axvline(base["estimate"], color=MUTED, linestyle=":", linewidth=1.5)
        axis.set_yticks(range(len(names)), [labels.get(n, n) for n in names])
        axis.invert_yaxis()
        axis.set_xlim(0, 1.05)
        axis.set_title(title, loc="left", fontsize=11)
        axis.set_xlabel("PR 曲線下面積")
        axis.grid(axis="y", visible=False)
    axes[0].text(base["estimate"] + 0.01, 2.45, "全猜負", fontsize=9, color=MUTED)
    save_figure(
        figure,
        "model_intervals",
        "各模型 PR 曲線下面積與 95% 區間",
        "點是測試集的估計值，線是重抽測試集 2,000 次的 95% 區間，不含訓練資料換一批的變動。"
        "灰色虛線與色帶是全猜負（正例率）的估計與區間。不做類別加權，正例門檻 6。",
    )


def run(
    metrics: pd.DataFrame,
    predictions: pd.DataFrame,
    importances: pd.DataFrame,
    bootstrap: pd.DataFrame,
    trees: TreeFits,
):
    pr_curves(predictions)
    feature_importance(importances)
    threshold_sensitivity(metrics)
    decision_trees(trees)
    confusion_matrices(metrics)
    model_intervals(bootstrap)
