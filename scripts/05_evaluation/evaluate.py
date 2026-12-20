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
from samples import read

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
    plot.save_table(factors(top_rules()), "factors")
    plot.save_table(sensitivity(), "factor_sensitivity")
    plot.save_table(category_compare(), "category_compare")
    early_performance.twitch_distributions(panel, labels)
    early_performance.later_viewers(panel, labels)
    early_performance.steam_reviews(panel, chosen, labels)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
