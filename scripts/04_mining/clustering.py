"""熱度曲線分群：兩個人工標示組，其餘用 KMeans（高斯混合模型的 EM 對照）。"""

from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from plot import BLUE, MUTED, ORANGE, percent, save_figure, save_table
from samples import WINDOW_MONTHS
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import minmax_scale

OUT = Path(__file__).parents[2] / "results" / "clustering"
# 分群輸入是相對月份 0–9；對照版本用 0–12
INPUT_MONTHS = 10
KS = range(2, 9)
SEEDS = range(1, 11)
# 依穩定性比較的結果選定，理由寫在 README
CHOSEN_K = 3
NEVER, ONCE = "從未上榜", "只上榜 1 個月"
# 有效款數低於這個值的月份，在曲線圖上畫成空心點
FEW_GAMES = 10
# 依平均在榜月數由少到多排列的各群名稱，換 CHOSEN_K 或資料後要重新看數字命名
NAMES = ["短暫上榜", "多月在榜", "高占比常駐"]


def inputs(panel: pd.DataFrame, months: int) -> pd.DataFrame:
    """一款一列：各月是否在榜，以及 log(實測占比 / 第 200 名占比) 的非負部分。

    只收這段月份榜單都有涵蓋的遊戲。
    """
    window = panel[panel["month_offset"].between(0, months - 1)]
    listed = window.pivot(index="igdb_id", columns="month_offset", values="in_top200")
    ratio = window["Avg_viewers_share"] / window["rank200_viewers_share"]
    strength = window.assign(strength=np.log(ratio).clip(lower=0).fillna(0.0)).pivot(
        index="igdb_id", columns="month_offset", values="strength"
    )
    covered = listed.notna().all(axis=1)
    table = pd.concat(
        [
            listed.add_prefix("listed_m").astype("Int64"),
            strength.add_prefix("strength_m"),
        ],
        axis=1,
    )
    return table[covered].sort_index()


def months_listed(vectors: pd.DataFrame) -> pd.Series:
    return vectors.filter(like="listed_m").sum(axis=1).astype(int)


def kmeans_fit(values: np.ndarray, k: int, seed: int) -> np.ndarray:
    # 每個種子只初始化一次，種子間的差異才看得出穩定性
    return KMeans(n_clusters=k, n_init=1, random_state=seed).fit_predict(values)


def em_fit(values: np.ndarray, k: int, seed: int) -> tuple[np.ndarray, float]:
    """回傳群別與平均對數概似。各欄視為獨立（對角共變異數）。"""
    model = GaussianMixture(
        n_components=k, covariance_type="diag", random_state=seed
    ).fit(values)
    return model.predict(values), model.score(values)


def sse(values: np.ndarray, labels: np.ndarray) -> float:
    return float(
        sum(
            ((values[labels == c] - values[labels == c].mean(axis=0)) ** 2).sum()
            for c in np.unique(labels)
        )
    )


def seed_runs(values: np.ndarray, method: str, k: int) -> tuple[list, np.ndarray]:
    """回傳各種子的群別，以及其中最好的一組。

    KMeans 取群內平方和最小的種子，EM 取對數概似最大的。
    """
    if method == "kmeans":
        runs = [kmeans_fit(values, k, seed) for seed in SEEDS]
        return runs, min(runs, key=lambda labels: sse(values, labels))
    fits = [em_fit(values, k, seed) for seed in SEEDS]
    return [labels for labels, _ in fits], max(fits, key=lambda fit: fit[1])[0]


def ordered(labels: np.ndarray, vectors: pd.DataFrame) -> pd.Series:
    """群號改成依平均在榜月數、平均強度由小到大的 1…k，讓編號不受種子影響。"""
    labels = pd.Series(labels, index=vectors.index)
    order = (
        pd.DataFrame(
            {
                "months": months_listed(vectors),
                "strength": vectors.filter(like="strength_m").mean(axis=1),
            }
        )
        .groupby(labels)
        .mean()
        .sort_values(["months", "strength"])
        .index
    )
    return labels.map({old: new for new, old in enumerate(order, start=1)})


def stability_table(values: np.ndarray) -> pd.DataFrame:
    rows = []
    for method in ("kmeans", "em"):
        for k in KS:
            seeds, chosen = seed_runs(values, method, k)
            agreement = [adjusted_rand_score(a, b) for a, b in combinations(seeds, 2)]
            sizes = np.unique(chosen, return_counts=True)[1]
            rows.append(
                {
                    "method": method,
                    "k": k,
                    "seeds": len(seeds),
                    "ari_mean": np.mean(agreement),
                    "ari_min": np.min(agreement),
                    "sse_best": sse(values, chosen) if method == "kmeans" else np.nan,
                    "clusters_found": len(sizes),
                    "smallest_cluster": sizes.min(),
                }
            )
    return pd.DataFrame(rows)


def stability_chart(table: pd.DataFrame, games: int) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(10, 3.8), layout="constrained")
    for method, label, color in (
        ("kmeans", "KMeans", BLUE),
        ("em", "高斯混合（EM）", ORANGE),
    ):
        rows = table[table["method"] == method]
        left.plot(rows["k"], rows["ari_mean"], color=color, marker="o", label=label)
        if method == "kmeans":
            right.plot(
                rows["k"], rows["sse_best"], color=color, marker="o", label=label
            )
    left.set_ylim(0, 1.05)
    left.set_title("不同種子結果的一致程度", loc="left", fontsize=11)
    left.set_ylabel("兩兩 adjusted Rand index 平均")
    right.set_title("KMeans 的群內平方和（最小的種子）", loc="left", fontsize=11)
    for axis in (left, right):
        axis.set_xlabel("群數")
        axis.legend()
    save_figure(
        figure,
        "stability",
        "群數與亂數種子的穩定性",
        f"第 0–9 月至少上榜 2 個月的 {games} 款遊戲；每個群數用 {len(SEEDS)} 個種子。"
        "adjusted Rand index 1 代表分組完全相同，0 代表和隨機分組差不多。",
        OUT,
    )


def curve_table(panel: pd.DataFrame, groups: pd.Series) -> pd.DataFrame:
    data = panel[panel["month_offset"].between(0, WINDOW_MONTHS - 1)].assign(
        group=panel["igdb_id"].map(groups)
    )
    by = data.groupby(["group", "month_offset"], observed=True)
    return pd.DataFrame(
        {
            "games": by.size(),
            "games_covered": by["in_top200"].count(),
            "listed_ratio": by["in_top200"].mean(),
            "games_with_share": by["Avg_viewers_share"].count(),
            "share_median": by["Avg_viewers_share"].median(),
        }
    ).reset_index()


def curve_chart(table: pd.DataFrame, sizes: pd.Series) -> None:
    names = list(sizes.index)
    figure, axes = plt.subplots(
        2, len(names), figsize=(3 * len(names), 6), sharex=True, sharey="row",
        layout="constrained",
    )  # fmt: skip
    for column, name in enumerate(names):
        rows = table[table["group"] == name]
        top, bottom = axes[0, column], axes[1, column]
        top.bar(rows["month_offset"], rows["listed_ratio"], color=MUTED, width=0.7)
        top.set_title(f"{name}\n{sizes[name]} 款", loc="left", fontsize=10)
        bottom.plot(rows["month_offset"], rows["share_median"], color=BLUE)
        few = rows["games_with_share"] < FEW_GAMES
        for mask, face in ((~few, BLUE), (few, "white")):
            bottom.plot(
                rows["month_offset"][mask], rows["share_median"][mask], color=BLUE,
                linestyle="none", marker="o", markersize=4, markerfacecolor=face,
            )  # fmt: skip
        for axis in (top, bottom):
            axis.axvspan(INPUT_MONTHS - 0.5, WINDOW_MONTHS - 0.5, color=MUTED,
                         alpha=0.1, linewidth=0)  # fmt: skip
        bottom.set_xticks(range(0, WINDOW_MONTHS, 3))
        bottom.set_xlabel("相對發售月")
    axes[0, 0].set_ylim(0, 1.02)
    axes[0, 0].yaxis.set_major_formatter(percent)
    axes[0, 0].set_ylabel("在榜比例")
    axes[1, 0].set_yscale("log")
    axes[1, 0].yaxis.set_major_formatter(percent)
    axes[1, 0].set_ylabel("在榜者觀眾占比中位數（對數尺度）")
    save_figure(
        figure,
        "curves",
        "各群的熱度曲線",
        f"全部 {sizes.sum()} 款，前兩欄是不進演算法的人工標示組，其餘是 KMeans "
        f"分成 {CHOSEN_K} 群。灰底的第 10–12 月不是分群輸入。"
        "各月分母是榜單涵蓋到該月的遊戲；占比只算當月在榜的遊戲。"
        f"空心點的中位數不到 {FEW_GAMES} 款算出，各月款數見 curves.csv。",
        OUT,
    )


def run(games: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """輸出分群結果，回傳 groups.csv 的內容，以 igdb_id 為索引。

    group 欄是含兩個人工標示組的 category。
    """
    names = games.set_index("igdb_id")["name"]
    vectors = inputs(panel, INPUT_MONTHS)
    listed = months_listed(vectors)
    main = vectors[listed >= 2]
    values = main.to_numpy(dtype=float)
    long = inputs(panel, WINDOW_MONTHS)
    long = long.loc[long.index.intersection(main.index)]

    stability = stability_table(values)
    save_table(stability, "stability", OUT)
    stability_chart(stability, len(main))

    def clusters(table: pd.DataFrame, method: str, source: np.ndarray) -> pd.Series:
        return ordered(seed_runs(source, method, CHOSEN_K)[1], table)

    kmeans = clusters(main, "kmeans", values)
    em = clusters(main, "em", values)
    nine = kmeans.loc[long.index]
    thirteen = clusters(long, "kmeans", long.to_numpy(dtype=float))
    scaled = clusters(main, "kmeans", minmax_scale(values))
    save_table(
        pd.DataFrame(
            [
                ("EM", len(main), adjusted_rand_score(kmeans, em), (kmeans == em).mean()),
                ("13 個月版本", len(long), adjusted_rand_score(nine, thirteen),
                 (nine == thirteen).mean()),
                ("各欄最小最大正規化", len(main), adjusted_rand_score(kmeans, scaled),
                 (kmeans == scaled).mean()),
            ],
            columns=["compared_with_main", "games", "ari", "same_cluster_ratio"],
        ),
        "comparison",
        OUT,
    )  # fmt: skip
    overlap = []
    for c in range(1, CHOSEN_K + 1):
        a, b = set(nine.index[nine == c]), set(thirteen.index[thirteen == c])
        overlap.append(
            (NAMES[c - 1], len(a), len(b), len(a & b), len(a & b) / len(a | b))
        )
    save_table(
        pd.DataFrame(
            overlap,
            columns=["group", "games_9", "games_13", "games_both", "jaccard"],
        ),
        "overlap_13_months",
        OUT,
    )

    order = [NEVER, ONCE, *NAMES]
    groups = pd.Series(
        np.where(listed == 0, NEVER, ONCE), index=vectors.index, name="group"
    )
    groups.loc[main.index] = [NAMES[c - 1] for c in kmeans]
    groups = groups.astype(pd.CategoricalDtype(order))

    save_table(
        vectors.assign(name=names).reset_index()[["igdb_id", "name", *vectors.columns]],
        "inputs",
        OUT,
    )
    assignments = pd.DataFrame(
        {
            "name": names.loc[vectors.index],
            "months_listed_0_9": listed,
            "group": groups,
            "cluster_em": em.astype("Int64").reindex(vectors.index),
            "cluster_13_months": thirteen.astype("Int64").reindex(vectors.index),
            "cluster_normalized": scaled.astype("Int64").reindex(vectors.index),
        }
    ).rename_axis("igdb_id")
    save_table(assignments.reset_index(), "groups", OUT)
    curves = curve_table(panel, groups)
    save_table(curves, "curves", OUT)
    curve_chart(curves, groups.value_counts(sort=False))
    return assignments
