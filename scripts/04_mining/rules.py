"""關聯規則：mlxtend 的 apriori，只保留結論是熱度曲線群別的規則。

前件只放發售時就知道的遊戲特徵。布林欄位只有「有」是項目：幾十個多數為
「無」的欄位若也當成項目，項目集組合會爆炸。
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from igdb_describe import GENRES, MODES, PERSPECTIVES, THEMES
from matplotlib.colors import LinearSegmentedColormap
from mlxtend.frequent_patterns import apriori, association_rules
from plot import BLUE, INK, MUTED, percent, save_figure, save_table, tint

PREFIXES = ("genre_", "theme_", "mode_", "perspective_")
HYPES_TREATMENTS = {"zero": "缺值當 0", "missing": "缺值當缺值"}
HYPES_LEVELS = {"low": "低", "mid": "中", "high": "高"}
SUPPORTS = (0.02, 0.05)
# 共同筆數低於這個值的規則標為筆數少
MIN_COUNT = 30
TOP_PER_GROUP = 5
# 散布圖標出提升度最高的幾條穩定規則
LABELED_RULES = 5
LABEL_OFFSETS = [(11, 8), (11, 8), (11, 8), (-11, 9), (-12, -11)]
GROUP = "group="


def cut_points(values: pd.Series) -> list[float]:
    """等頻三分的切點：相異值的中點裡，累積筆數最接近三分位的兩個。

    同一個值不拆到兩段。
    """
    counts = values.value_counts().sort_index()
    cumulative = counts.cumsum().to_numpy()
    distinct = counts.index.to_numpy()
    points = []
    for part in (1, 2):
        nearest = np.abs(cumulative - cumulative[-1] * part / 3).argmin()
        points.append(float(distinct[nearest] + distinct[nearest + 1]) / 2)
    return points


def features(games: pd.DataFrame, treatment: str) -> tuple[pd.DataFrame, str]:
    """回傳一款一列的布林項目表，以及期待度各段的數值範圍說明。"""
    flags = games[[c for c in games.columns if c.startswith(PREFIXES)]] == 1
    hypes = games["hypes"].fillna(0) if treatment == "zero" else games["hypes"]
    low, high = cut_points(hypes.dropna())
    masks = {
        "low": hypes <= low,
        "mid": (hypes > low) & (hypes <= high),
        "high": hypes > high,
    }
    levels = pd.DataFrame({f"hypes={HYPES_LEVELS[k]}": m for k, m in masks.items()})
    spans = [f"(-inf-{low:g}]", f"({low:g}-{high:g}]", f"({high:g}-inf)"]
    ranges = "、".join(
        f"{level} {span}"
        for level, span in zip(HYPES_LEVELS.values(), spans, strict=True)
    )
    return pd.concat([levels, flags], axis=1), ranges


def mine(data: pd.DataFrame) -> pd.DataFrame:
    """支持度達最低門檻、結論是單一群別的規則：antecedents 與 group。"""
    itemsets = apriori(data, min_support=SUPPORTS[0], use_colnames=True)
    found = association_rules(itemsets, metric="confidence", min_threshold=0.0)
    is_group = found["consequents"].map(
        lambda items: len(items) == 1 and next(iter(items)).startswith(GROUP)
    )
    pure = found["antecedents"].map(
        lambda items: not any(item.startswith(GROUP) for item in items)
    )
    found = found[is_group & pure]
    return pd.DataFrame(
        {
            "antecedents": found["antecedents"].map(lambda items: tuple(sorted(items))),
            "group": found["consequents"].map(
                lambda items: next(iter(items)).removeprefix(GROUP)
            ),
        }
    )


def wilson(successes: int, total: int) -> tuple[float, float]:
    """比例的 95% Wilson 區間。"""
    z = 1.959964
    p = successes / total
    denominator = 1 + z * z / total
    center = p + z * z / (2 * total)
    spread = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (center - spread) / denominator, (center + spread) / denominator


def rule_table(data: pd.DataFrame, groups: pd.Series) -> pd.DataFrame:
    members = pd.DataFrame(
        {f"{GROUP}{name}": groups == name for name in groups.cat.categories}
    )
    base = groups.value_counts(normalize=True)
    rows = []
    for items, group in mine(pd.concat([data, members], axis=1)).itertuples(
        index=False
    ):
        covered = data[list(items)].all(axis=1)
        premise = int(covered.sum())
        both = int((covered & (groups == group)).sum())
        lower, upper = wilson(both, premise)
        rows.append(
            {
                "antecedent": " & ".join(items),
                "items": len(items),
                "group": group,
                "count": both,
                "antecedent_count": premise,
                "support": both / len(data),
                "confidence": both / premise,
                "base_rate": base[group],
                "lift": both / premise / base[group],
                "lift_low": lower / base[group],
                "lift_high": upper / base[group],
                "meets_5pct": int(both / len(data) >= SUPPORTS[1]),
                "few": int(both < MIN_COUNT),
                # 區間跨過 1 代表連高於或低於基準都不能確定
                "unstable_lift": int(lower <= base[group] <= upper),
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["group", "lift", "count", "antecedent"], ascending=[True, False, False, True]
    )


def top_rules(table: pd.DataFrame) -> pd.DataFrame:
    """每群取提升度最高、筆數足夠且穩定的規則。

    前件包含某條更短規則、提升度又沒有更高的規則不重複列。
    """
    usable = table[
        (table["few"] == 0) & (table["unstable_lift"] == 0) & (table["lift"] > 1)
    ]
    picked = []
    for _, rules in usable.groupby("group", sort=False):
        lifts = {
            frozenset(a.split(" & ")): lift
            for a, lift in zip(rules["antecedent"], rules["lift"], strict=True)
        }
        chosen: list[set] = []
        for index, rule in rules.iterrows():
            items = set(rule["antecedent"].split(" & "))
            redundant = any(
                other < items and lift >= rule["lift"] for other, lift in lifts.items()
            )
            # 和已選規則互為子集合的只留一條，避免同一組特徵佔滿名額
            if redundant or any(items <= c or c <= items for c in chosen):
                continue
            chosen.append(items)
            picked.append(index)
            if len(chosen) == TOP_PER_GROUP:
                break
    return table.loc[picked]


def robustness(high: pd.Series, assignments: pd.DataFrame) -> list[dict]:
    """「期待度高」對在榜較久那一端的提升度，換幾種「在榜較久」的定義重算。"""
    group = assignments["group"]
    em, normalized = assignments["cluster_em"], assignments["cluster_normalized"]
    definitions = {
        "多月在榜": group == "多月在榜",
        "多月在榜或高占比常駐": group.isin(["多月在榜", "高占比常駐"]),
        "EM 在榜最久的群": em.eq(em.max()),
        "正規化版本在榜最久的群": normalized.eq(normalized.max()),
        "第 0–9 月在榜至少 6 個月": assignments["months_listed_0_9"] >= 6,
    }
    rows = []
    for name, members in definitions.items():
        members = members.fillna(False).astype(bool).reindex(high.index)
        rows.append(
            {
                "definition": name,
                "games": int(members.sum()),
                "count": int((members & high).sum()),
                "confidence": members[high].mean(),
                "base_rate": members.mean(),
                "lift": members[high].mean() / members.mean(),
            }
        )
    return rows


def readable(antecedent: str) -> str:
    """hypes=低 → 期待度低，genre_adventure → 冒險。"""
    names = {
        "genre_": GENRES,
        "theme_": THEMES,
        "mode_": MODES,
        "perspective_": PERSPECTIVES,
    }
    items = []
    for item in antecedent.split(" & "):
        if item.startswith("hypes="):
            items.append("期待度" + item.removeprefix("hypes="))
            continue
        prefix = next(p for p in names if item.startswith(p))
        items.append(names[prefix][item.removeprefix(prefix)])
    return "、".join(items)


def scatter(table: pd.DataFrame) -> None:
    """全部規則的支持度、信賴度與提升度；標號的是穩定規則裡提升度最高的幾條。"""
    solid = table[(table["few"] == 0) & (table["unstable_lift"] == 0)]
    best = solid.nlargest(LABELED_RULES, "lift")
    colors = LinearSegmentedColormap.from_list("lift", [tint(BLUE, 0.15), "#0b3a73"])
    figure, axis = plt.subplots(figsize=(10, 5.6), layout="constrained")
    points = axis.scatter(table["support"], table["confidence"], c=table["lift"],
                          cmap=colors, s=14, alpha=0.75, linewidths=0)  # fmt: skip
    axis.scatter(best["support"], best["confidence"], s=60, facecolors="none",
                 edgecolors=INK, linewidths=1.2)  # fmt: skip
    notes = []
    for number, row in enumerate(best.itertuples(), start=1):
        # 標號依序換方向，避免相鄰的圈互相壓到
        offset = LABEL_OFFSETS[(number - 1) % len(LABEL_OFFSETS)]
        axis.annotate(str(number), (row.support, row.confidence), xytext=offset,
                      textcoords="offset points", fontsize=10, fontweight="bold",
                      ha="center", va="center")  # fmt: skip
        notes.append(
            f"{number}　{readable(row.antecedent)} → {row.group}"
            f"（{row.count} 款，提升度 {row.lift:.2f}）"
        )
    axis.axvline(0.05, color=MUTED, linestyle=":", linewidth=1)
    axis.text(0.052, 1.0, "支持度 5%", fontsize=9, color=MUTED, va="top")
    axis.set_xlabel("支持度")
    axis.set_ylabel("信賴度")
    axis.xaxis.set_major_formatter(percent)
    axis.yaxis.set_major_formatter(percent)
    axis.set_ylim(0, 1.02)
    figure.colorbar(points, ax=axis, label="提升度", shrink=0.8)
    save_figure(
        figure,
        "rules_scatter",
        f"關聯規則：支持度、信賴度與提升度（共 {len(table):,} 條）",
        "期待度空值當 0，最低支持度 2%，結論是熱度曲線群別。顏色是提升度。"
        f"圈出的是同時符合條件且落在該群的遊戲至少 30 款、提升度區間不含 1 的規則中，提升度最高的 {LABELED_RULES} 條：\n"
        + "\n".join(notes),
    )


def run(games: pd.DataFrame, assignments: pd.DataFrame) -> None:
    games = games.set_index("igdb_id").sort_index()
    groups = assignments["group"]
    groups = groups.reindex(games.index)
    if groups.isna().any():
        raise RuntimeError("有遊戲沒有群別")
    summary, sensitivity = [], []
    for treatment, text in HYPES_TREATMENTS.items():
        data, ranges = features(games, treatment)
        sensitivity += [
            {"hypes_missing_as": text, **row}
            for row in robustness(data["hypes=高"], assignments)
        ]
        table = rule_table(data, groups)
        table["group"] = pd.Categorical(
            table["group"], categories=groups.cat.categories
        )
        table = table.sort_values("group", kind="stable")
        save_table(table, f"rules_hypes_{treatment}")
        save_table(top_rules(table), f"top_rules_hypes_{treatment}")
        if treatment == "zero":
            scatter(table)
        solid = (table["few"] == 0) & (table["unstable_lift"] == 0)
        summary.append(
            {
                "hypes_missing_as": text,
                "hypes_ranges": ranges,
                "games": len(data),
                "rules_2pct": len(table),
                "rules_5pct": int(table["meets_5pct"].sum()),
                "rules_few": int(table["few"].sum()),
                "rules_unstable_lift": int(table["unstable_lift"].sum()),
                "rules_solid_lift_above_1": int((solid & (table["lift"] > 1)).sum()),
            }
        )
    save_table(pd.DataFrame(summary), "summary")
    save_table(pd.DataFrame(sensitivity), "robustness_hypes_high")
