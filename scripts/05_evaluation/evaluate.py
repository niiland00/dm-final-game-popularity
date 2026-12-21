"""跨方法對照：分群、關聯規則、分類、描述分析的結果互相比對，不重跑也不新增模型。

用法：
    uv run scripts/05_evaluation/evaluate.py

讀 results/ 與 data/processed/，寫到 results/evaluation/。
"""

import sys
from pathlib import Path

# 樣本、標籤、切分與圖表樣式沿用探勘階段的定義
sys.path.insert(0, str(Path(__file__).parents[1] / "04_mining"))

import early_performance
import pandas as pd
import plot
from classify_data import ATTRIBUTE_PREFIXES, MAIN_THRESHOLD, label, sample, split
from igdb_describe import MIN_GAMES
from matplotlib import pyplot as plt
from rules import MIN_COUNT
from samples import PROCESSED, read

RAW = PROCESSED.parent / "raw"
GROUPS = ["從未上榜", "只上榜 1 個月", "短暫上榜", "多月在榜", "高占比常駐"]
# 分類標籤「持續上榜」對應在榜較久的兩群
LONG_GROUPS = GROUPS[3:]
SHORT_GROUPS = GROUPS[:2]
# 遊戲屬性在 RandomForest 的名次在這之內才算重要；連續的曲線特徵占掉大部分重要度
TOP_ATTRIBUTES = 10
# 名次門檻的敏感度
TOP_ALTERNATIVES = (5, 10, 15, 20)


def result(path: str) -> pd.DataFrame:
    return pd.read_csv(plot.RESULTS / path, encoding="utf-8-sig")


def group_label(part: pd.Series, labels: pd.Series) -> pd.DataFrame:
    groups = result("clustering/groups.csv").set_index("igdb_id")["group"]
    data = pd.DataFrame(
        {"group": groups.loc[labels.index], "set": part, "positive": labels}
    )
    rows = []
    for name in GROUPS:
        members = data[data["group"] == name]
        row = {"group": name, "all_games": int((groups == name).sum())}
        for key, subset in {
            "sample": members,
            "train": members[members["set"] == "train"],
            "test": members[members["set"] == "test"],
        }.items():
            row[f"{key}_games"] = len(subset)
            row[f"{key}_positives"] = int(subset["positive"].sum())
            row[f"{key}_positive_rate"] = (
                subset["positive"].mean() if len(subset) else None
            )
        rows.append(row)
    return pd.DataFrame(rows)


def check_labels(part: pd.Series, labels: pd.Series) -> None:
    """data/processed/ 要和產生 results/ 時相同，否則交叉表對不上其他數字。"""
    expected = result("classification/split.csv").set_index("set")
    predicted = result("classification/predictions.csv")
    actual = predicted.drop_duplicates("igdb_id").set_index("igdb_id")["actual"]
    same = (
        all(
            (part == name).sum() == row["games"]
            and labels[part == name].sum() == row["positives"]
            for name, row in expected.iterrows()
        )
        and set(actual.index) == set(part[part == "test"].index)
        and (labels.loc[actual.index] == actual).all()
    )
    if not same:
        raise SystemExit("data/processed/ 和 results/classification/ 對不上")


def top_rules() -> pd.DataFrame:
    """兩種期待度處理的代表規則，相同前件與群別只算一次。"""
    both = pd.concat(
        result(f"rules/top_rules_hypes_{mode}.csv") for mode in ("zero", "missing")
    )
    return both.drop_duplicates(["antecedent", "group"])


def rules_with(rules: pd.DataFrame, item: str, groups: list[str]) -> int:
    items = rules["antecedent"].str.split(" & ")
    return int((items.map(lambda i: item in i) & rules["group"].isin(groups)).sum())


def factors(rules: pd.DataFrame) -> pd.DataFrame:
    """每個遊戲屬性在代表規則、RandomForest、訓練集正例率三處的表現。"""
    importance = result("classification/rf_importance.csv")
    importance = importance[importance["balance"] == "none"]
    rates = result("classification/train_positive_rates.csv").set_index("feature")
    attribute = importance["feature"].str.startswith(tuple(ATTRIBUTE_PREFIXES)) | (
        importance["feature"] == "hypes"
    )
    ranked = {}
    for version, rows in importance.groupby("version"):
        rows = rows.sort_values(["share", "feature"], ascending=[False, True])
        only = rows[attribute.loc[rows.index]]
        ranked[version] = (
            dict(zip(rows["feature"], rows["share"], strict=True)),
            {name: i for i, name in enumerate(rows["feature"], 1)},
            {name: i for i, name in enumerate(only["feature"], 1)},
        )
    labels = importance.drop_duplicates("feature").set_index("feature")["label"]
    out = []
    for name in sorted(importance.loc[attribute, "feature"].unique()):
        # 期待度在規則裡分成三段，長的一端看「高」，短的一端看「低」
        long_item, short_item = (
            ("hypes=高", "hypes=低") if name == "hypes" else (name, name)
        )
        row = {
            "feature": name,
            "label": labels[name],
            "long_group_rules": rules_with(rules, long_item, LONG_GROUPS),
            "short_group_rules": rules_with(rules, short_item, SHORT_GROUPS),
        }
        for version, (share, rank, attribute_rank) in sorted(ranked.items()):
            row[f"rf_share_{version}"] = share[name]
            row[f"rf_rank_{version}"] = rank[name]
            row[f"rf_attribute_rank_{version}"] = attribute_rank[name]
        for column in ("positive_rate_yes", "positive_rate_no", "games_yes"):
            row[f"train_{column}"] = rates.at[name, column]
        in_rules = row["long_group_rules"] + row["short_group_rules"] > 0
        important = any(r[2][name] <= TOP_ATTRIBUTES for r in ranked.values())
        row["in_both_methods"] = int(in_rules and important)
        out.append(row)
    table = pd.DataFrame(out)
    return table.sort_values(
        ["in_both_methods", "rf_attribute_rank_month1"], ascending=[False, True]
    )


def sensitivity() -> pd.DataFrame:
    """換代表規則的範圍與名次門檻時，「兩種方法都出現」的名單。"""
    every = pd.concat(
        result(f"rules/rules_hypes_{mode}.csv") for mode in ("zero", "missing")
    )
    # 兩版的同名規則區間不同，先篩再去重，才不會漏掉只在一版穩定的規則
    solid = every[
        (every["few"] == 0) & (every["unstable_lift"] == 0) & (every["lift"] > 1)
    ].drop_duplicates(["antecedent", "group"])
    top = top_rules()
    variants = {
        "代表規則": top,
        "代表規則且支持度 5%": top[top["meets_5pct"] == 1],
        "所有筆數足夠且提升度穩定大於 1 的規則": solid,
    }
    rows = []
    for name, rules in variants.items():
        table = factors(rules)
        in_rules = table["long_group_rules"] + table["short_group_rules"] > 0
        best = table[["rf_attribute_rank_month1", "rf_attribute_rank_month3"]].min(
            axis=1
        )
        for top_n in TOP_ALTERNATIVES:
            chosen = table[in_rules & (best <= top_n)]
            rows.append(
                {
                    "rules": name,
                    "top_attributes": top_n,
                    "count": len(chosen),
                    "features": "、".join(chosen["label"]),
                }
            )
    return pd.DataFrame(rows)


def category_compare() -> pd.DataFrame:
    """類型與題材：發售當月占比、在榜月數、代表規則、訓練集正例率的方向。"""
    rules = top_rules()
    rates = result("classification/train_positive_rates.csv").set_index("feature")
    curve = result("describe/twitch_curve.csv").set_index("month_offset")
    overall_share = curve.at[0, "share_median"]
    rows = []
    for prefix, file in (("genre_", "igdb_genre"), ("theme_", "igdb_theme")):
        for item in result(f"describe/{file}.csv").itertuples():
            if item.release_listed_games < MIN_GAMES:
                continue
            name = prefix + item.category
            yes = rates.at[name, "positive_rate_yes"]
            no = rates.at[name, "positive_rate_no"]
            attention = item.release_share_median > overall_share
            rows.append(
                {
                    "feature": name,
                    "label": rates.at[name, "label"],
                    "release_share_median": item.release_share_median,
                    "overall_share_median": overall_share,
                    "months_median": item.months_median,
                    "long_group_rules": rules_with(rules, name, LONG_GROUPS),
                    "short_group_rules": rules_with(rules, name, SHORT_GROUPS),
                    "train_games_yes": int(rates.at[name, "games_yes"]),
                    "train_positive_rate_yes": yes,
                    "train_positive_rate_no": no,
                    "release_share_above_overall": int(attention),
                    "positive_rate_above_rest": int(yes > no),
                    "same_direction": int(attention == (yes > no)),
                    "few_train_games": int(rates.at[name, "games_yes"] < MIN_COUNT),
                }
            )
    return pd.DataFrame(rows)


def figure(table: pd.DataFrame) -> None:
    fig, axis = plt.subplots(figsize=(8, 3.8))
    positions = range(len(table))
    axis.barh(positions, table["sample_positive_rate"], color=plot.BLUE)
    for y, row in zip(positions, table.itertuples(), strict=True):
        if not row.sample_games:
            axis.text(0.01, y, "不在分類樣本", va="center", fontsize=9)
            continue
        text = (
            f"{row.sample_positive_rate:.1%}"
            f"（{row.sample_positives}／{row.sample_games}）"
        )
        axis.text(row.sample_positive_rate + 0.01, y, text, va="center", fontsize=9)
    axis.set_yticks(positions, table["group"])
    axis.invert_yaxis()
    axis.set_xlim(0, 1.2)
    axis.set_xticks([0, 0.25, 0.5, 0.75, 1])
    axis.xaxis.set_major_formatter(plot.percent)
    axis.grid(axis="y", visible=False)
    plot.save_figure(
        fig,
        "group_label",
        "各熱度曲線群別中「後期持續上榜」的比例",
        "分類樣本 1,138 款。群別用第 0–9 月的曲線，標籤看第 4–12 月，"
        "第 4–9 月兩邊都用到，一致性有一部分是定義造成的。",
    )


def funnel(games: pd.DataFrame, chosen: pd.DataFrame, part: pd.Series) -> None:
    """KDD 流程與樣本數一路怎麼縮小，數字都從資料算。"""
    sources = {
        "Twitch 月榜": f"{raw_count('twitch_top_games_monthly', 'Game'):,} 列",
        "IGDB 遊戲資料": f"{raw_count('igdb_games_2016_2023', 'igdb_id'):,} 款",
        "Steam 遊戲資料": f"{raw_count('steam_games', 'appID'):,} 款",
    }
    steps = [
        ("前處理", "清理、去重、\n統一格式"),
        ("轉換", "對齊相對月份、\n換算占比"),
        ("探勘", "描述、分群、\n關聯規則、分類"),
        ("評估", "跨方法對照、\n檢查限制"),
    ]
    figure, (flow, bars) = plt.subplots(
        2, 1, figsize=(11, 7.2), height_ratios=[1, 1.15], layout="constrained"
    )
    flow.set_xlim(-1.5, 11)
    flow.set_ylim(0, 3)
    flow.axis("off")
    for y, (name, count) in zip((2.35, 1.5, 0.65), sources.items(), strict=True):
        flow.text(0.4, y, f"{name}\n原始 {count}", ha="center", va="center", fontsize=9,
                  bbox={"boxstyle": "round,pad=0.4", "facecolor": plot.tint(plot.BLUE, 0.12),
                        "edgecolor": plot.BLUE})  # fmt: skip
        flow.annotate(
            "",
            (2.6, 1.5),
            (2.0, y),
            arrowprops={"arrowstyle": "->", "color": plot.MUTED},
        )
    for x, (name, note) in zip((3.5, 5.5, 7.5, 9.7), steps, strict=True):
        flow.text(x, 1.5, f"{name}\n{note}", ha="center", va="center", fontsize=10,
                  bbox={"boxstyle": "round,pad=0.5", "facecolor": "white",
                        "edgecolor": plot.MUTED})  # fmt: skip
    for start, end in ((4.35, 4.65), (6.35, 6.65), (8.55, 8.85)):
        flow.annotate(
            "",
            (end, 1.5),
            (start, 1.5),
            arrowprops={"arrowstyle": "->", "color": plot.MUTED},
        )
    flow.text(4.5, 0.25, f"整合成一款一列的 games.csv：{len(games):,} 款", ha="center", fontsize=10, color=plot.INK)  # fmt: skip

    counts = part.value_counts()
    rows = [
        ("研究範圍（描述、分群、關聯規則）", len(games), [(len(games), plot.BLUE, "")]),
        ("分類樣本（發售初期就上榜）", len(chosen), [(len(chosen), plot.BLUE, "")]),
        (
            "切分",
            len(chosen),
            [
                (counts["train"], plot.BLUE, "訓練"),
                (counts["gap"], plot.MUTED, "未使用"),
                (counts["test"], plot.ORANGE, "測試"),
            ],
        ),
    ]
    widest = len(games)
    for y, (name, total, segments) in enumerate(rows):
        left = (widest - total) / 2
        for size, color, tag in segments:
            bars.barh(
                y,
                size,
                left=left,
                color=color,
                edgecolor="white",
                linewidth=2,
                height=0.62,
            )
            text = f"{tag}\n{size:,}" if tag else f"{size:,}"
            bars.text(left + size / 2, y, text, ha="center", va="center", fontsize=10, color="white")  # fmt: skip
            left += size
        bars.text(-20, y, name, ha="right", va="center", fontsize=10)
    bars.set_xlim(-20, widest)
    bars.set_ylim(len(rows) - 0.4, -0.6)
    bars.axis("off")
    plot.save_figure(
        figure,
        "kdd_funnel",
        "資料探勘流程與樣本數",
        "條的長度與款數成比例。分類樣本是發售當月或下個月在前 200 名、且第 0–12 月榜單完整涵蓋的遊戲；"
        "2020 年發售的遊戲讓訓練遊戲的觀察期在測試開始前結束，所以不使用。",
    )


def raw_count(name: str, column: str) -> int:
    """原始檔的資料列數，只讀一欄。"""
    path = RAW / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"缺少 {path.name}，先跑 scripts/01_collection/init_data.py")
    # 榜單混用 UTF-8 與 cp1252，只數列數，欄位內容不重要
    return len(
        pd.read_csv(
            path, usecols=[column], encoding="utf-8-sig", encoding_errors="replace"
        )
    )


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    chosen = sample(games)
    part = split(chosen)
    labels = label(panel, chosen.index, MAIN_THRESHOLD)
    check_labels(part, labels)
    plot.setup("evaluation")
    cross = group_label(part, labels)
    plot.save_table(cross, "group_label")
    figure(cross)
    funnel(games, chosen, part)
    plot.save_table(factors(top_rules()), "factors")
    plot.save_table(sensitivity(), "factor_sensitivity")
    plot.save_table(category_compare(), "category_compare")
    early_performance.twitch_distributions(panel, labels)
    early_performance.later_viewers(panel, labels)
    early_performance.steam_reviews(panel, chosen, labels)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
