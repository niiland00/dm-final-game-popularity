"""分類模型：預測已在發售初期上榜的遊戲，之後是否持續上榜。

用法：
    uv run scripts/04_mining/classify.py

讀 data/processed/，結果寫到 results/classification/。
"""

import itertools

import classify_figures
import numpy as np
import pandas as pd
import plot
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
)
from classify_models import BALANCES, MODELS, Fitted, fit_predict
from igdb_describe import GENRES, MODES, PERSPECTIVES, THEMES
from samples import read
from sklearn.metrics import average_precision_score
from sklearn.tree import export_text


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
        "average_precision": average_precision_score(result["actual"], result["score"]),
    }


def bootstrap(predictions: pd.DataFrame) -> pd.DataFrame:
    """重抽測試集得到的 95% 區間。所有模型用同一批重抽樣本，模型間的差才能配對。

    只反映測試集抽到哪些遊戲，不含訓練資料換一批的變動。
    """
    runs = {
        key: result[["actual", "predicted", "score"]].to_numpy(dtype=float).T
        for key, result in predictions.groupby(["version", "model", "balance"])
    }
    size = next(iter(runs.values())).shape[1]
    draws = np.random.default_rng(0).integers(size, size=(2000, size))
    rows, areas = [], {}

    def add(metric, run, other, estimate, sampled):
        low, high = np.nanquantile(sampled, [0.025, 0.975])
        row = dict(zip(("version", "model", "balance"), run, strict=True))
        row["other_model"] = other
        row |= {"metric": metric, "estimate": estimate, "low": low, "high": high}
        rows.append(row)

    def measure(actual, predicted, score):
        hits = (actual * predicted).sum()
        # 沒有正例預測時精確率沒有定義
        precision = hits / predicted.sum() if predicted.sum() else np.nan
        return (
            average_precision_score(actual, score),
            precision,
            hits / actual.sum(),
        )

    for run, values in runs.items():
        sampled = np.array([measure(*values[:, draw]) for draw in draws]).T
        areas[run] = sampled[0]
        names = ("average_precision", "precision", "recall")
        for name, estimate, column in zip(
            names, measure(*values), sampled, strict=True
        ):
            if not np.isnan(estimate):
                add(name, run, "", estimate, column)
    for first, second in itertools.combinations(runs, 2):
        # 同一版本、都不做類別加權的模型兩兩相減
        if first[0] == second[0] and first[2] == second[2] == "none":
            estimate = measure(*runs[first])[0] - measure(*runs[second])[0]
            sampled = areas[first] - areas[second]
            add("average_precision_gap", first, second[1], estimate, sampled)
    return pd.DataFrame(rows)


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
        if feature.kind == "binary":
            for value, key in ((1, "yes"), (0, "no")):
                members = labels[column == value]
                row[f"games_{key}"] = len(members)
                row[f"positive_rate_{key}"] = members.mean()
        elif feature.kind == "numeric":
            row["median_positive"] = column[labels == 1].median()
            row["median_negative"] = column[labels == 0].median()
        rows.append(row)
    return pd.DataFrame(rows).astype({"games_yes": "Int64", "games_no": "Int64"})


def importance(fitted: Fitted, chosen: list) -> pd.DataFrame:
    """RandomForest 的不純度重要度，one-hot 展開的欄位加回原特徵。"""
    share = pd.Series(fitted.model.feature_importances_, index=fitted.columns)
    share.index = share.index.str.replace(r"^game_type_.*", "game_type", regex=True)
    share = share.groupby(level=0).sum()
    result = pd.DataFrame(
        {
            "feature": [f.name for f in chosen],
            "label": [f.label for f in chosen],
            "share": [share[f.name] for f in chosen],
        }
    )
    return result.sort_values(["share", "feature"], ascending=[False, True])


def _mark_missing(model, rules: str) -> str:
    """export_text 不標缺值走向：在缺值會走到的那一側的條件行後面加「（含缺值）」。

    條件行出現的順序是先序走訪：節點的「<=」行、左子樹、「>」行、右子樹。
    """
    tree = model.tree_

    def sides(node: int):
        if tree.children_left[node] == -1:
            return
        yield node, True
        yield from sides(tree.children_left[node])
        yield node, False
        yield from sides(tree.children_right[node])

    pending = sides(0)
    lines = []
    for line in rules.splitlines():
        if "|--- " in line and "weights:" not in line:
            node, is_left = next(pending)
            if tree.missing_go_to_left[node] == is_left:
                line += "（含缺值）"
        lines.append(line)
    return "\n".join(lines)


def tree_rules(fitted: Fitted, chosen: list) -> str:
    labels = {f.name: f.label for f in chosen}
    names = [
        labels.get(c, c.replace("game_type_", "版本類型：")) for c in fitted.columns
    ]
    model = fitted.model
    header = (
        f"ccp_alpha={model.ccp_alpha:.6g}，葉節點 {model.get_n_leaves()} 個。"
        "缺值（該月不在前 200 名）走標有「含缺值」的一側"
    )
    rules = export_text(model, feature_names=names, decimals=4, show_weights=True)
    return f"{header}\n{_mark_missing(model, rules.rstrip())}"


def main() -> None:
    games, panel = read("games"), read("panel_monthly")
    plot.setup("classification")
    chosen_games = sample(games)
    part = split(chosen_games)
    translations = GENRES | THEMES | MODES | PERSPECTIVES
    third = panel[panel["month_offset"] == 3].set_index("igdb_id")
    listed_m3 = third.loc[chosen_games.index, "in_top200"].astype(int)

    metrics, predictions, trees, importances = [], [], [], []
    drawn_trees = {}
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
                for balance in BALANCES:
                    fitted = fit_predict(algorithm, balance, data, used, labels, part)
                    result = fitted.result.copy()
                    result.insert(0, "actual", test_labels)
                    results[version, algorithm, balance] = result
                    if is_main and algorithm == "DecisionTree":
                        title = f"=== {version} / {balance} ==="
                        trees.append(f"{title}\n{tree_rules(fitted, used)}")
                        drawn_trees[version, balance] = (
                            fitted,
                            {f.name: f.label for f in used},
                        )
                    if is_main and algorithm == "RandomForest":
                        ranked = importance(fitted, used)
                        ranked.insert(0, "balance", balance)
                        ranked.insert(0, "version", version)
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
    # 指標要能從這個檔重算，分數不能四捨五入成同分
    plot.save_table(predictions, "predictions", float_format="%.17g")
    intervals = bootstrap(predictions)
    plot.save_table(intervals, "bootstrap")
    plot.save_table(importances, "rf_importance")
    (plot.OUT / "tree_rules.txt").write_text(
        "\n\n".join(trees) + "\n", encoding="utf-8", newline="\n"
    )
    classify_figures.run(metrics, predictions, importances, intervals, drawn_trees)
    print(f"輸出到 {plot.OUT}")


if __name__ == "__main__":
    main()
