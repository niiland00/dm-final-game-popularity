"""關聯規則：Weka Apriori 的類別關聯規則模式，類別是熱度曲線群別。

前件只放發售時就知道的遊戲特徵。布林欄位的「無」寫成缺值：Apriori 沒有前件
長度上限，幾十個多數為「無」的欄位當成項目會讓項目集組合爆炸。
"""

import re
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import weka
from plot import save_table

OUT = Path(__file__).parents[2] / "results" / "rules"
PREFIXES = ("genre_", "theme_", "mode_", "perspective_")
HYPES_TREATMENTS = {"zero": "缺值當 0", "missing": "缺值當缺值"}
HYPES_LEVELS = {"low": "低", "mid": "中", "high": "高"}
SUPPORTS = (0.02, 0.05)
# 共同筆數低於這個值的規則標為筆數少
MIN_COUNT = 30
TOP_PER_GROUP = 5
RULE = re.compile(r"^\s*\d+\. (.+) (\d+) ==> group=(\S+) (\d+)\s")


def features(games: pd.DataFrame, treatment: str) -> pd.DataFrame:
    flags = games[[c for c in games.columns if c.startswith(PREFIXES)]]
    table = pd.DataFrame(
        {
            name: pd.Categorical(np.where(column == 1, "1", None), categories=["1"])
            for name, column in flags.items()
        },
        index=games.index,
    )
    hypes = games["hypes"].fillna(0) if treatment == "zero" else games["hypes"]
    table.insert(0, "hypes", hypes)
    return table


def discretize_hypes(table: pd.DataFrame, work: Path) -> tuple[pd.Series, str]:
    """用 Weka 對期待度做等頻三分，回傳類別欄與各段的數值範圍說明。"""
    source, output = work / "hypes.arff", work / "hypes_binned.arff"
    weka.write_arff(source, table[["hypes"]], "hypes")
    weka.run(
        "weka.filters.unsupervised.attribute.Discretize",
        "-F", "-B", "3", "-R", "first", "-i", str(source), "-o", str(output),
    )  # fmt: skip
    header = output.read_text(encoding="utf-8")
    declared = re.search(r"@attribute hypes \{(.*)\}", header).group(1)
    intervals = [label.strip("'\\") for label in declared.split(",")]
    if len(intervals) != len(HYPES_LEVELS):
        raise RuntimeError(f"期待度沒有分成三段：{declared}")
    codes = dict(zip(intervals, HYPES_LEVELS, strict=True))
    values = [codes.get(row[0].strip("'\\")) for row in weka.read_data(output)]
    binned = pd.Series(
        pd.Categorical(values, categories=list(HYPES_LEVELS)), index=table.index
    )
    ranges = "、".join(
        f"{HYPES_LEVELS[code]} {span}"
        for code, span in zip(HYPES_LEVELS, intervals, strict=True)
    )
    return binned, ranges


def apriori(arff: Path, minimum: float) -> list[tuple]:
    """回傳 (前件項目, 前件筆數, 群別代碼, 共同筆數)。"""
    output = weka.run(
        "weka.associations.Apriori", "-t", str(arff), "-A", "-c", "-1",
        "-N", "10000000", "-T", "0", "-C", "0.0",
        # 上限低於 1 會丟掉支持度高於它的項目；遞減量讓第一輪就到下限
        "-U", "1.0", "-M", str(minimum), "-D", str(1 - minimum),
    )  # fmt: skip
    found = []
    for line in output.splitlines():
        match = RULE.match(line)
        if match:
            items = tuple(sorted(match.group(1).split()))
            found.append(
                (items, int(match.group(2)), match.group(3), int(match.group(4)))
            )
    return found


def wilson(successes: int, total: int) -> tuple[float, float]:
    """比例的 95% Wilson 區間。"""
    z = 1.959964
    p = successes / total
    denominator = 1 + z * z / total
    center = p + z * z / (2 * total)
    spread = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (center - spread) / denominator, (center + spread) / denominator


def describe(item: str) -> str:
    name, value = item.split("=")
    return f"hypes={HYPES_LEVELS[value]}" if name == "hypes" else name


def rule_table(data: pd.DataFrame, codes: dict, work: Path, tag: str) -> pd.DataFrame:
    arff = work / f"{tag}.arff"
    weka.write_arff(arff, data, tag)
    low, high = (apriori(arff, minimum) for minimum in SUPPORTS)
    strict = {(items, group) for items, _, group, _ in high}
    holds = {
        f"{name}={value}": data[name].eq(value).to_numpy()
        for name in data.columns[:-1]
        for value in data[name].cat.categories
    }
    base = data["group"].value_counts(normalize=True)
    rows = []
    for items, premise, group, both in low:
        covered = np.logical_and.reduce([holds[item] for item in items])
        counted = int((covered & data["group"].eq(group).to_numpy()).sum())
        if (int(covered.sum()), counted) != (premise, both):
            raise RuntimeError(f"Weka 的筆數和資料不符：{items} => {group}")
        lower, upper = wilson(both, premise)
        rows.append(
            {
                "antecedent": " & ".join(describe(item) for item in items),
                "items": len(items),
                "group": codes[group],
                "count": both,
                "antecedent_count": premise,
                "support": both / len(data),
                "confidence": both / premise,
                "base_rate": base[group],
                "lift": both / premise / base[group],
                "lift_low": lower / base[group],
                "lift_high": upper / base[group],
                "meets_5pct": int((items, group) in strict),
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


def run(games: pd.DataFrame, groups: pd.Series) -> None:
    games = games.set_index("igdb_id").sort_index()
    order = list(groups.cat.categories)
    codes = {f"g{index}": name for index, name in enumerate(order)}
    label = groups.cat.rename_categories(list(codes)).reindex(games.index)
    if label.isna().any():
        raise RuntimeError("有遊戲沒有群別")
    summary = []
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for treatment, text in HYPES_TREATMENTS.items():
            data = features(games, treatment)
            data["hypes"], ranges = discretize_hypes(data, work)
            data["group"] = label
            table = rule_table(data, codes, work, f"rules_{treatment}")
            table["group"] = pd.Categorical(table["group"], categories=order)
            table = table.sort_values("group", kind="stable")
            save_table(table, f"rules_hypes_{treatment}", OUT)
            save_table(top_rules(table), f"top_rules_hypes_{treatment}", OUT)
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
                    "rules_solid_lift_above_1": int(
                        (solid & (table["lift"] > 1)).sum()
                    ),
                }
            )
    save_table(pd.DataFrame(summary), "summary", OUT)
