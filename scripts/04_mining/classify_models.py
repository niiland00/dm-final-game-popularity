"""三種分類器：特徵表進去，測試集的預測與模型本身出來。

決策樹與 RandomForest 直接吃缺值。CategoricalNB 只吃類別，連續欄位在這裡
依訓練資料的三分位離散化，缺值自成一類。
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from classify_data import Feature
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import CategoricalNB
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight

MODELS = ("DecisionTree", "RandomForest", "NaiveBayes")
# balanced：兩類在訓練時的總權重相等，測試資料不受影響
BALANCES = ("none", "balanced")
SEED = 1


@dataclass(frozen=True)
class Fitted:
    # index 是測試集的 igdb_id；欄位 predicted、score（正例機率）
    result: pd.DataFrame
    model: object
    # 模型實際看到的欄位名
    columns: list[str]
    # 只有決策樹有：每個節點經過的訓練遊戲，[負例款數, 正例款數]，不含類別加權
    node_counts: np.ndarray | None = None


def _tree_matrix(data: pd.DataFrame) -> pd.DataFrame:
    """名目欄位 game_type 展開成 0/1，避免樹把類別編號當成大小。"""
    return pd.get_dummies(data, columns=["game_type"], dtype=int)


def _nb_matrix(
    data: pd.DataFrame, chosen: list[Feature], train: pd.Series
) -> tuple[pd.DataFrame, list[int]]:
    codes, sizes = {}, []
    for feature in chosen:
        name, column = feature.name, data[feature.name]
        if feature.kind == "numeric":
            edges = np.unique(np.nanquantile(column[train], [1 / 3, 2 / 3]))
            code = np.searchsorted(edges, column)
            code[column.isna()] = len(edges) + 1
            size = len(edges) + 2
        else:
            code, categories = pd.factorize(column, sort=True)
            size = len(categories)
        codes[name] = code
        sizes.append(size)
    return pd.DataFrame(codes, index=data.index), sizes


def _decision_tree(x: pd.DataFrame, y: pd.Series, class_weight: str | None):
    """修剪強度 ccp_alpha 用訓練資料的 5 折交叉驗證挑。"""
    tree = DecisionTreeClassifier(class_weight=class_weight, random_state=SEED)
    path = tree.cost_complexity_pruning_path(x, y)
    # 最大的 alpha 把樹剪到只剩根節點
    alphas = np.unique(path.ccp_alphas[:-1].clip(min=0))
    search = GridSearchCV(
        tree,
        {"ccp_alpha": alphas},
        scoring="average_precision",
        cv=StratifiedKFold(5, shuffle=True, random_state=SEED),
    )
    return search.fit(x, y).best_estimator_


def fit_predict(
    algorithm: str,
    balance: str,
    data: pd.DataFrame,
    chosen: list[Feature],
    labels: pd.Series,
    part: pd.Series,
) -> Fitted:
    data = data[[feature.name for feature in chosen]]
    train, test = part == "train", part == "test"
    class_weight = "balanced" if balance == "balanced" else None
    if algorithm == "NaiveBayes":
        x, sizes = _nb_matrix(data, chosen, train)
        # CategoricalNB 沒有 class_weight 參數，用等效的樣本權重
        weight = compute_sample_weight(class_weight, labels[train])
        model = CategoricalNB(min_categories=sizes)
        model.fit(x[train], labels[train], sample_weight=weight)
    else:
        x = _tree_matrix(data)
        if algorithm == "DecisionTree":
            model = _decision_tree(x[train], labels[train], class_weight)
        else:
            model = RandomForestClassifier(
                n_estimators=500, class_weight=class_weight, random_state=SEED
            ).fit(x[train], labels[train])
    result = pd.DataFrame(
        {
            "predicted": model.predict(x[test]),
            "score": model.predict_proba(x[test])[:, 1],
        },
        index=x.index[test],
    )
    node_counts = None
    if algorithm == "DecisionTree":
        reach = model.decision_path(x[train]).T.astype(int)
        actual = labels[train].to_numpy()
        node_counts = np.column_stack([reach @ (actual == 0), reach @ (actual == 1)])
    return Fitted(result, model, list(x.columns), node_counts)
