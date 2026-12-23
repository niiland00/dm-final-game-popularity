from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

GAMES_CSV = Path("data/processed/games.csv")
PANEL_CSV = Path("data/processed/panel_monthly.csv")
OUT_TRAIN = Path("results/weka_train.arff")
OUT_TEST = Path("results/weka_test.arff")

EARLY_COL = "early_top200"
TARGET_COL = "persistent_top200"

KEEP_PANEL_EARLY_COLS = [
    "Avg_viewers_share",
    "Avg_channels_share",
    "Avg_viewer_ratio",
    "Streamers",
    "Peak_viewers",
    "rank200_viewers_share",
]

FORBIDDEN_COLS = {
    "rating", "rating_count",
    "aggregated_rating", "aggregated_rating_count",
    "total_rating", "total_rating_count",
    "steam_metacritic_score",
    "steam_price", "steam_is_free", "steam_dlc_count",
    "steam_achievements", "steam_supported_languages",
    "steam_owners", "steam_positive", "steam_negative", "steam_peak_ccu",
    "is_series",
    "twitch_peak_month", "twitch_months_in_top200",
    "twitch_months_observed", "twitch_share_month3_to_month1",
    "steam_aligned",
    "igdb_release_date", "twitch_release_date", "steam_release_date",
    "release_gap_months",
}

HIGH_CARD_COLS = {
    "name", "game_name", "twitch_name", "slug", "url",
    "appid", "steam_appid", "twitch_game_id", "igdb_id",
    "steam_name_on_steam", "steam_genres", "steam_categories",
    "steam_developers", "steam_publishers",
}

FORCE_NOMINAL_COLS = {"game_type", TARGET_COL}


def escape_arff_val(val: str) -> str:
    cleaned = val.replace("\\", "\\\\").replace("'", "\\'").replace("\r", " ").replace("\n", " ")
    return f"'{cleaned}'"


def parse_year(df: pd.DataFrame) -> pd.Series:
    for col in ("twitch_release_date", "igdb_release_date", "steam_release_date"):
        if col in df.columns:
            s = pd.to_datetime(df[col], errors="coerce").dt.year
            if s.notna().any():
                return s
    raise ValueError("找不到可用的發售日期欄位")


def build_panel_features_and_target(panel: pd.DataFrame, join_col: str) -> pd.DataFrame:
    p = panel.copy()
    p[join_col] = pd.to_numeric(p[join_col], errors="coerce").astype("Int64")
    p["_m"] = pd.to_numeric(p["month_offset"], errors="coerce")
    p["_hit"] = (pd.to_numeric(p["in_top200"], errors="coerce").fillna(0) > 0).astype(int)

    late = p[p["_m"].between(4, 12, inclusive="both")]
    late_agg = late.groupby(join_col, as_index=False)["_hit"].sum()
    late_agg[TARGET_COL] = np.where(late_agg["_hit"] >= 6, "yes", "no")

    metrics = [c for c in KEEP_PANEL_EARLY_COLS if c in p.columns]
    early = p[p["_m"].between(0, 1, inclusive="both")].copy()

    frames = [late_agg[[join_col, TARGET_COL]]]
    for m_val in (0, 1):
        sub_m = early[early["_m"] == m_val]
        if sub_m.empty or not metrics:
            continue
        agg_m = sub_m.groupby(join_col, as_index=False)[metrics].mean()
        agg_m = agg_m.rename(columns={c: f"early_m{m_val}_{c}" for c in metrics})
        frames.append(agg_m)

    early_hits = early.groupby(join_col, as_index=False)["_hit"].sum().rename(columns={"_hit": "early_m0_m1_hits"})
    frames.append(early_hits)

    merged = frames[0]
    for f in frames[1:]:
        merged = merged.merge(f, on=join_col, how="left")
    return merged


def is_strict_numeric(series: pd.Series) -> bool:
    non_null = series.dropna()
    if non_null.empty:
        return True
    if pd.api.types.is_bool_dtype(non_null):
        return False
    if pd.api.types.is_numeric_dtype(non_null):
        return True
    converted = pd.to_numeric(non_null.astype(str).str.strip(), errors="coerce")
    return converted.notna().all()


def build_header(df_all: pd.DataFrame, feature_cols: list[str], target_col: str, relation: str) -> tuple[list[str], dict[str, str]]:
    lines = [f"@relation {relation}", ""]
    attr_types: dict[str, str] = {}

    for col in feature_cols + [target_col]:
        s = df_all[col]
        if col not in FORCE_NOMINAL_COLS and is_strict_numeric(s):
            lines.append(f"@attribute {col} numeric")
            attr_types[col] = "numeric"
        else:
            if pd.api.types.is_bool_dtype(s):
                vals = sorted({"1" if bool(v) else "0" for v in s.dropna()})
            else:
                vals = sorted({str(v).strip() for v in s.dropna() if str(v).strip() != ""})
            quoted = ", ".join(escape_arff_val(v) for v in vals)
            lines.append(f"@attribute {col} {{{quoted}}}")
            attr_types[col] = "nominal"

    lines.extend(["", "@data"])
    return lines, attr_types


def write_arff(df: pd.DataFrame, feature_cols: list[str], target_col: str, header: list[str], attr_types: dict[str, str], out_path: Path) -> None:
    cols = feature_cols + [target_col]
    rows: list[str] = []

    for row in df[cols].itertuples(index=False):
        parts: list[str] = []
        for col, val in zip(cols, row):
            if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))) or pd.isna(val):
                parts.append("?")
                continue
            txt = str(val).strip()
            if txt == "" or txt.lower() in {"nan", "none", "null", "inf", "-inf"}:
                parts.append("?")
                continue
            if attr_types[col] == "numeric":
                num = pd.to_numeric(txt, errors="coerce")
                parts.append("?" if pd.isna(num) or np.isinf(num) else str(num))
            else:
                if isinstance(val, (bool, np.bool_)):
                    txt = "1" if bool(val) else "0"
                parts.append(escape_arff_val(txt))
        rows.append(",".join(parts))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(header + rows) + "\n", encoding="utf-8")


def main() -> None:
    join_col = "igdb_id"
    games = pd.read_csv(GAMES_CSV, low_memory=False)
    panel = pd.read_csv(PANEL_CSV, low_memory=False)

    games[join_col] = pd.to_numeric(games[join_col], errors="coerce").astype("Int64")
    panel_feat = build_panel_features_and_target(panel, join_col)
    df = games.merge(panel_feat, on=join_col, how="inner")

    if EARLY_COL in df.columns:
        df = df[pd.to_numeric(df[EARLY_COL], errors="coerce") == 1].copy()

    years = parse_year(df)
    train_df = df[years.between(2016, 2019, inclusive="both")].copy()
    test_df = df[years.between(2021, 2023, inclusive="both")].copy()
    scoped_df = pd.concat([train_df, test_df], ignore_index=True)

    drop_cols = FORBIDDEN_COLS | HIGH_CARD_COLS | {EARLY_COL, TARGET_COL}
    feature_cols = [c for c in df.columns if c not in drop_cols]

    header_train, attr_types = build_header(scoped_df, feature_cols, TARGET_COL, "twitch_train")
    header_test, _ = build_header(scoped_df, feature_cols, TARGET_COL, "twitch_test")

    write_arff(train_df, feature_cols, TARGET_COL, header_train, attr_types, OUT_TRAIN)
    write_arff(test_df, feature_cols, TARGET_COL, header_test, attr_types, OUT_TEST)
    print("Regenerated ARFF with FORCE_NOMINAL_COLS.")


if __name__ == "__main__":
    main()
