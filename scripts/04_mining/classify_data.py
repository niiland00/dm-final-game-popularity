"""分類資料：樣本、標籤、特徵清單、依發售時間的切分與 ARFF。"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from samples import fully_observed

# 標籤看相對月份 4–12
LABEL_MONTHS = range(4, 13)
MAIN_THRESHOLD = 6
THRESHOLDS = range(4, 9)
# 版本名稱 → 預測時點：該相對月份結束
CUTOFFS = {"month1": 1, "month3": 3}
# 這個月起發售的遊戲是測試集。訓練遊戲的第 12 月要早於它
TEST_START = pd.Period("2021-01", "M")
# 期待度空值的兩種處理
HYPES_MODES = ("zero", "missing")

ATTRIBUTE_PREFIXES = {
    "genre_": "類型",
    "theme_": "題材",
    "mode_": "模式",
    "perspective_": "視角",
}


@dataclass(frozen=True)
class Feature:
    name: str
    label: str
    # None 代表發售時就知道，否則是取值的相對月份
    month: int | None
    reason: str
    in_naive_bayes: bool = True


def sample(games: pd.DataFrame) -> pd.DataFrame:
    """發售當月或下個月在榜，且榜單完整涵蓋相對月份 0–12 的遊戲。"""
    chosen = fully_observed(games)
    return chosen[chosen["early_top200"] == 1].set_index("igdb_id").sort_index()


def label(panel: pd.DataFrame, ids: pd.Index, threshold: int) -> pd.Series:
    later = panel[panel["month_offset"].isin(LABEL_MONTHS)]
    listed = later.groupby("igdb_id")["in_top200"].sum()
    return (listed.loc[ids] >= threshold).astype(int)


def split(games: pd.DataFrame) -> pd.Series:
    """每款遊戲屬於 train、test，或因第 12 月碰到測試期而不用的 gap。"""
    month = pd.to_datetime(games["twitch_release_date"]).dt.to_period("M")
    part = pd.Series("gap", index=games.index)
    part[month + LABEL_MONTHS[-1] < TEST_START] = "train"
    part[month >= TEST_START] = "test"
    return part


def monthly_features(month: int) -> list[Feature]:
    known = f"第 {month} 個月結束時，該月榜單已經公布"
    return [
        Feature(f"listed_m{month}", f"第 {month} 月在榜", month, known),
        Feature(f"log_viewers_share_m{month}", f"第 {month} 月觀眾占比", month, known),
        # 和觀眾占比相關 0.79，NaiveBayes 假設特徵獨立，只留一個
        Feature(
            f"channels_share_m{month}",
            f"第 {month} 月頻道數占比",
            month,
            known,
            in_naive_bayes=False,
        ),
        Feature(f"viewer_ratio_m{month}", f"第 {month} 月每台平均觀眾", month, known),
        Feature(
            f"peak_ratio_m{month}", f"第 {month} 月最高／平均觀看人數", month, known
        ),
    ]


def features(
    games: pd.DataFrame, cutoff: int, translations: dict[str, str]
) -> list[Feature]:
    chosen = [
        Feature("release_month", "發售月份（1–12）", None, "發售日本身"),
        Feature("game_type", "遊戲版本類型", None, "本體、重製等，發售時已經決定"),
        Feature("hypes", "發售前期待度", None, "IGDB 定義為發售前的追蹤人數"),
    ]
    for column in games.columns:
        for prefix, kind in ATTRIBUTE_PREFIXES.items():
            if column.startswith(prefix):
                key = column.removeprefix(prefix)
                chosen.append(
                    Feature(
                        column,
                        f"{kind}：{translations.get(key, key)}",
                        None,
                        "遊戲內容的屬性，發售時可知（IGDB 標記是抓取當下的版本）",
                    )
                )
    for month in range(cutoff + 1):
        chosen += monthly_features(month)
    return chosen


def table(
    games: pd.DataFrame,
    panel: pd.DataFrame,
    chosen: list[Feature],
    cutoff: int,
    hypes: str,
) -> pd.DataFrame:
    """一款一列、欄位依 chosen 排列的特徵表。"""
    # 預測時點之後的列在這裡就丟掉，下面的計算拿不到
    early = panel[
        panel["month_offset"].between(0, cutoff) & panel["igdb_id"].isin(games.index)
    ]
    data = games.copy()
    data["release_month"] = pd.to_datetime(data["twitch_release_date"]).dt.month
    if hypes == "zero":
        data["hypes"] = data["hypes"].fillna(0)
    for month, rows in early.groupby("month_offset"):
        rows = rows.set_index("igdb_id").loc[games.index]
        # 不在榜的月份沒有數字，留空值而不是 0
        data[f"listed_m{month}"] = rows["in_top200"].astype(int)
        data[f"log_viewers_share_m{month}"] = np.log10(rows["Avg_viewers_share"])
        # 頻道數不到 1 的月份來源記 0，不能取對數
        data[f"channels_share_m{month}"] = rows["Avg_channels_share"]
        data[f"viewer_ratio_m{month}"] = rows["Avg_viewer_ratio"]
        data[f"peak_ratio_m{month}"] = rows["Peak_viewers"] / rows["Avg_viewers"]
    return data[[feature.name for feature in chosen]]


def _nominal_values(name: str, column: pd.Series) -> list[str] | None:
    if name == "game_type":
        return sorted(column.unique())
    if name.startswith(("listed_", *ATTRIBUTE_PREFIXES)):
        return ["0", "1"]
    return None


def write_arff(path: Path, data: pd.DataFrame, labels: pd.Series, part: pd.Series):
    """寫出 train、test 兩個 ARFF 到 path_train.arff、path_test.arff。"""
    header = ["@relation top200"]
    columns = []
    for name in data.columns:
        column = data[name]
        values = _nominal_values(name, column)
        if values is None:
            header.append(f"@attribute {name} numeric")
            text = column.map(lambda v: "?" if pd.isna(v) else f"{v:.6g}")
        else:
            quoted = ",".join(f"'{v}'" for v in values)
            header.append(f"@attribute {name} {{{quoted}}}")
            text = column.map(lambda v: f"'{v}'")
        columns.append(text)
    header.append("@attribute label {0,1}")
    columns.append(labels.astype(str))
    rows = pd.concat(columns, axis=1).agg(",".join, axis=1)
    path.parent.mkdir(parents=True, exist_ok=True)
    for name in ("train", "test"):
        lines = [*header, "@data", *rows[part == name]]
        Path(f"{path}_{name}.arff").write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )
