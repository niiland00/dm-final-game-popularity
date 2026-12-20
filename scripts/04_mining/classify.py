"""分類模型：預測已在發售初期上榜的遊戲，之後是否持續上榜。

用法：
    uv run scripts/04_mining/classify.py

讀 data/processed/，ARFF 寫到 data/mining/classification/，
結果寫到 results/classification/。
"""

import re
from pathlib import Path

import classify_figures
import pandas as pd
import plot
import weka_cli
from classify_data import (
    CUTOFFS,
    HYPES_MODES,
    MAIN_THRESHOLD,
    THRESHOLDS,
    features,
    label,
    sample,
    split,
    table,
    write_arff,
)
from igdb_describe import GENRES, THEMES
from samples import read

ARFF = Path(__file__).parents[2] / "data" / "mining" / "classification"
OTHER_NAMES = {
    "battle_royale": "大逃殺", "co_operative": "合作",
    "massively_multiplayer_online_mmo": "大型多人線上", "multiplayer": "多人",
    "single_player": "單人", "split_screen": "分割畫面", "auditory": "聽覺",
    "bird_view_isometric": "俯瞰／等角", "first_person": "第一人稱",
    "side_view": "側視", "text": "文字", "third_person": "第三人稱",
    "virtual_reality": "虛擬實境",
}  # fmt: skip
MODELS = {
    "J48": ("weka.classifiers.trees.J48", []),
    "RandomForest": (
        "weka.classifiers.trees.RandomForest",
        ["-I", "500", "-S", "1", "-attribute-importance", "-num-decimal-places", "4"],
    ),
    "NaiveBayes": ("weka.classifiers.bayes.NaiveBayes", []),
}
# balanced：ClassBalancer 只在建模時調整訓練資料的權重，讓兩類總權重相等
BALANCES = ("none", "balanced")
PREDICTION = re.compile(r"^\d+,\d:([01]),\d:([01]),\+?,\*?(-?[\d.]+),\*?(-?[\d.]+)")


def weka_args(model: str, balance: str, arff: Path, extra: list[str]) -> list[str]:
    main_class, options = MODELS[model]
    common = ["-t", f"{arff}_train.arff", "-T", f"{arff}_test.arff", *extra]
    if balance == "none":
        return [main_class, *common, *options]
    wrapper = ["weka.classifiers.meta.FilteredClassifier", *common]
    wrapper += ["-F", "weka.filters.supervised.instance.ClassBalancer"]
    return [*wrapper, "-W", main_class, "--", *options]


def predict(model: str, balance: str, arff: Path) -> pd.DataFrame:
    """測試集每一列的實際值、預測值與正例機率。"""
    option = "weka.classifiers.evaluation.output.prediction.CSV"
    extra = ["-classifications", f"{option} -distribution -decimals 12"]
    output = weka_cli.run(*weka_args(model, balance, arff, extra))
    rows = [m.groups() for line in output.splitlines() if (m := PREDICTION.match(line))]
    result = pd.DataFrame(rows, columns=["actual", "predicted", "negative", "score"])
    return result.astype(float).drop(columns="negative")


def average_precision(actual: pd.Series, score: pd.Series) -> float:
    """PR 曲線下面積：各分數門檻的精確率，以召回率增量加權。同分併成一個門檻。"""
    steps = actual.groupby(score).agg(["sum", "size"]).sort_index(ascending=False)
    hits = steps["sum"].cumsum()
    precision = hits / steps["size"].cumsum()
    return float((precision * steps["sum"]).sum() / actual.sum())


def evaluate(result: pd.DataFrame) -> dict:
    actual, predicted = result["actual"] == 1, result["predicted"] == 1
    tp, fp = int((actual & predicted).sum()), int((~actual & predicted).sum())
    fn, tn = int((actual & ~predicted).sum()), int((~actual & ~predicted).sum())
    return {
        "test_games": len(result),
        "test_positives": tp + fn,
        "positive_rate": (tp + fn) / len(result),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        # 沒有任何正例預測時，精確率沒有定義
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "pr_auc": average_precision(result["actual"], result["score"]),
    }


def baselines(labels: pd.Series, listed_m3: pd.Series) -> dict[str, pd.DataFrame]:
    zero = pd.Series(0, index=labels.index)
    return {
        "all_negative": pd.DataFrame(
            {"actual": labels, "predicted": zero, "score": zero}
        ),
        "listed_month3": pd.DataFrame(
            {"actual": labels, "predicted": listed_m3, "score": listed_m3}
        ),
    }


def split_summary(games: pd.DataFrame, labels: pd.Series, part: pd.Series):
    release = pd.to_datetime(games["twitch_release_date"]).dt.strftime("%Y-%m")
    rows = []
    for name in ("train", "gap", "test"):
        members = part == name
        rows.append(
            {
                "set": name,
                "games": int(members.sum()),
                "positives": int(labels[members].sum()),
                "positive_rate": labels[members].mean(),
                "release_from": release[members].min(),
                "release_to": release[members].max(),
            }
        )
    return pd.DataFrame(rows)


def train_rates(data: pd.DataFrame, labels: pd.Series, chosen: list) -> pd.DataFrame:
    """訓練集裡每個 0/1 特徵有無時的正例率，以及數值特徵在正負例的中位數。"""
    rows = []
    for feature in chosen:
        column = data[feature.name]
        row = {"feature": feature.name, "label": feature.label}
        if feature.name.startswith(("listed_", "genre_", "theme_", "mode_", "persp")):
            for value, key in ((1, "yes"), (0, "no")):
                members = labels[column == value]
                row[f"games_{key}"] = len(members)
                row[f"positive_rate_{key}"] = members.mean()
        elif feature.name != "game_type":
            row["median_positive"] = column[labels == 1].median()
            row["median_negative"] = column[labels == 0].median()
        rows.append(row)
    return pd.DataFrame(rows).astype({"games_yes": "Int64", "games_no": "Int64"})


def model_text(model: str, balance: str, arff: Path) -> str:
    return weka_cli.run(*weka_args(model, balance, arff, []))


def tree_text(output: str) -> str:
    found = re.search(
        r"J48 pruned tree\n-+\n(.*?Size of the tree :\s*\d+)", output, re.DOTALL
    )
    return found.group(1).strip()


def importance(output: str) -> pd.DataFrame:
    """RandomForest 的不純度重要度。total 是每個節點的平均減少量乘節點數。"""
    found = re.findall(r"^\s*([\d.E-]+)\s+\(\s*(\d+)\)\s+(\S+)$", output, re.MULTILINE)
    result = pd.DataFrame(found, columns=["mean_decrease", "nodes", "feature"])
    result = result.astype({"mean_decrease": float, "nodes": int})
    result["total"] = result["mean_decrease"] * result["nodes"]
    result["share"] = result["total"] / result["total"].sum()
    return result.sort_values(["total", "feature"], ascending=[False, True])


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    plot.setup("classification")
    chosen_games = sample(games)
    part = split(chosen_games)
    translations = GENRES | THEMES | OTHER_NAMES
    third = panel[panel["month_offset"] == 3].set_index("igdb_id")
    listed_m3 = third.loc[chosen_games.index, "in_top200"].astype(int)

    metrics, predictions, trees, importances = [], [], [], []
    runs = [(threshold, "zero") for threshold in THRESHOLDS]
    runs += [(MAIN_THRESHOLD, mode) for mode in HYPES_MODES if mode != "zero"]
    for threshold, hypes in runs:
        is_main = threshold == MAIN_THRESHOLD and hypes == "zero"
        labels = label(panel, chosen_games.index, threshold)
        test_labels = labels[part == "test"]
        results = {}
        for version, cutoff in CUTOFFS.items():
            chosen = features(chosen_games, cutoff, translations)
            data = table(chosen_games, panel, chosen, cutoff, hypes)
            for algorithm in MODELS:
                used = [
                    f for f in chosen if algorithm != "NaiveBayes" or f.in_naive_bayes
                ]
                arff = ARFF / f"t{threshold}_{hypes}_{version}_{algorithm}"
                write_arff(arff, data[[f.name for f in used]], labels, part)
                for balance in BALANCES:
                    result = predict(algorithm, balance, arff)
                    if not (
                        result["actual"].to_numpy() == test_labels.to_numpy()
                    ).all():
                        raise ValueError(f"{arff.name} 的預測列和測試集對不上")
                    result.index = test_labels.index
                    results[version, algorithm, balance] = result
                    if is_main and algorithm != "NaiveBayes":
                        output = model_text(algorithm, balance, arff)
                        if algorithm == "J48":
                            title = f"=== {version} / {balance} ==="
                            trees.append(f"{title}\n{tree_text(output)}")
                        else:
                            ranked = importance(output)
                            ranked.insert(0, "balance", balance)
                            ranked.insert(0, "version", version)
                            names = {f.name: f.label for f in chosen}
                            ranked.insert(3, "label", ranked["feature"].map(names))
                            importances.append(ranked)
            if is_main and version == "month3":
                plot.save_table(
                    train_rates(data[part == "train"], labels[part == "train"], chosen),
                    "train_positive_rates",
                )
                plot.save_table(
                    pd.DataFrame(
                        {
                            "feature": f.name,
                            "label": f.label,
                            "source_month": "發售時"
                            if f.month is None
                            else f"第 {f.month} 月",
                            "month1_version": f.month is None or f.month <= 1,
                            "month3_version": True,
                            "naive_bayes": f.in_naive_bayes,
                            "known_because": f.reason,
                        }
                        for f in chosen
                    ),
                    "features",
                )
        test_listed = listed_m3[part == "test"]
        for name, result in baselines(test_labels, test_listed).items():
            version = "month3" if name == "listed_month3" else "any"
            results[version, name, "none"] = result
        for (version, model, balance), result in results.items():
            run = {"threshold": threshold, "hypes": hypes, "version": version}
            metrics.append(
                run | {"model": model, "balance": balance} | evaluate(result)
            )
            if is_main:
                frame = result.reset_index()
                frame.insert(1, "version", version)
                frame.insert(2, "model", model)
                frame.insert(3, "balance", balance)
                predictions.append(frame)
        if is_main:
            plot.save_table(split_summary(chosen_games, labels, part), "split")
        print(f"完成：門檻 {threshold}、期待度 {hypes}", flush=True)

    metrics = pd.DataFrame(metrics)
    predictions = pd.concat(predictions)
    importances = pd.concat(importances)
    plot.save_table(metrics, "metrics")
    plot.save_table(predictions, "predictions")
    plot.save_table(importances, "rf_importance")
    (plot.OUT / "j48_trees.txt").write_text(
        "\n\n".join(trees) + "\n", encoding="utf-8", newline="\n"
    )
    classify_figures.run(metrics, predictions, importances)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
