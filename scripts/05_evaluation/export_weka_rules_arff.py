from pathlib import Path
import pandas as pd

# 1. 讀取檔案
ROOT = Path(__file__).resolve().parents[2]
games_path = ROOT / "data" / "processed" / "games.csv"
groups_path = ROOT / "results" / "clustering" / "groups.csv"
out_dir = ROOT / "results" / "rules"
out_dir.mkdir(parents=True, exist_ok=True)

games = pd.read_csv(games_path)
groups = pd.read_csv(groups_path)

# 自動找出 groups.csv 裡的群別欄位（排除 igdb_id、name 等識別欄）
group_candidates = [c for c in groups.columns if c not in ("igdb_id", "twitch_game_id", "steam_appid", "name")]
group_col = "group" if "group" in groups.columns else group_candidates[0]
print(f"使用群別欄位：{group_col}，類別有：{groups[group_col].dropna().unique().tolist()}")

# 2. 用 igdb_id 合併 games.csv 與 groups.csv
df = pd.merge(games, groups[["igdb_id", group_col]], on="igdb_id", how="inner")
print(f"合併完成，共 {len(df)} 筆遊戲")

# 把 groups.csv 裡的中文群別映射成純 ASCII 英文（避免 Weka 讀檔亂碼）
group_map = {
    "從未上榜": "never_listed",
    "只上榜 1 個月": "only_1m",
    "短暫上榜": "short_lived",
    "多月在榜": "multi_month",
    "高占比常駐": "high_share_resident",
}
df[group_col] = df[group_col].astype(str).str.strip().map(group_map).fillna(df[group_col])

# 3. 挑選前件欄位（類型、題材、模式、視角）
binary_cols = [
    c for c in df.columns
    if c.startswith(("genre_", "theme_", "mode_", "perspective_"))
]

# 4. 定義期待度 hypes 離散化（完全對齊組員文件的切點）
def bin_hypes_zero(val):
    if pd.isna(val) or val <= 0:
        return "low"      # 0（含缺值）
    elif val <= 4:
        return "mid"      # 1-4
    else:
        return "high"     # 5 以上

def bin_hypes_missing(val):
    if pd.isna(val) or val <= 0:
        return "?"        # 維持缺值
    elif val <= 2:
        return "low"      # 1-2
    elif val <= 9:
        return "mid"      # 3-9
    else:
        return "high"     # 10 以上

# 5. 輸出 ARFF 的共用函式
def export_arff(data: pd.DataFrame, hypes_series: pd.Series, out_path: Path, relation_name: str):
    group_values = sorted(data[group_col].dropna().astype(str).unique().tolist())
    
    lines = [f"@relation {relation_name}", ""]
    # 0/1 特徵只宣告 {yes}，0 全部寫成 ? 防止 Apriori 組合爆炸
    for col in binary_cols:
        lines.append(f"@attribute {col} {{yes}}")
    lines.append("@attribute hypes_level {low,mid,high}")
    # 最後一欄放群別（加上單引號避免中文或空白造成 Weka 讀檔錯誤）
    quoted_groups = ",".join(f"'{g}'" for g in group_values)
    lines.append(f"@attribute group {{{quoted_groups}}}")
    lines.extend(["", "@data"])

    for idx, row in data.iterrows():
        vals = []
        for col in binary_cols:
            vals.append("yes" if row[col] == 1 else "?")
        vals.append(hypes_series.loc[idx])
        g = row[group_col]
        vals.append("?" if pd.isna(g) else f"'{g}'")
        lines.append(",".join(vals))

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"已輸出：{out_path}")

# 6. 產生兩個版本
export_arff(df, df["hypes"].apply(bin_hypes_zero), out_dir / "weka_rules_hypes_zero.arff", "twitch_rules_hypes_zero")
export_arff(df, df["hypes"].apply(bin_hypes_missing), out_dir / "weka_rules_hypes_missing.arff", "twitch_rules_hypes_missing")