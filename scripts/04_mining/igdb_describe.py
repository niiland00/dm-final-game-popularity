"""IGDB 類型、題材、發售前期待度與 Twitch 熱度的關係。"""

import matplotlib.pyplot as plt
import pandas as pd
from plot import BLUE, MUTED, percent, plain, save_figure, save_table

# 款數少於這個數的類別不畫進圖，CSV 仍保留並標記
MIN_GAMES = 20
GENRES = {
    "adventure": "冒險", "arcade": "街機", "card_board_game": "卡牌與桌遊",
    "fighting": "格鬥", "hack_and_slash_beat_em_up": "砍殺與清版",
    "indie": "獨立", "moba": "MOBA", "music": "音樂", "platform": "平台跳躍",
    "point_and_click": "指向點擊", "puzzle": "解謎", "quiz_trivia": "問答",
    "racing": "競速", "real_time_strategy_rts": "即時戰略",
    "role_playing_rpg": "角色扮演", "shooter": "射擊", "simulator": "模擬",
    "sport": "運動", "strategy": "策略", "tactical": "戰術",
    "turn_based_strategy_tbs": "回合制策略", "visual_novel": "視覺小說",
}  # fmt: skip
THEMES = {
    "4x_explore_expand_exploit_and_exterminate": "4X", "action": "動作",
    "business": "經營", "comedy": "喜劇", "drama": "劇情", "educational": "教育",
    "fantasy": "奇幻", "historical": "歷史", "horror": "恐怖", "kids": "兒童",
    "mystery": "懸疑", "non_fiction": "寫實", "open_world": "開放世界",
    "party": "派對", "romance": "戀愛", "sandbox": "沙盒",
    "science_fiction": "科幻", "stealth": "潛行", "survival": "生存",
    "thriller": "驚悚", "warfare": "戰爭",
}  # fmt: skip


def category_table(games: pd.DataFrame, prefix: str, labels: dict) -> pd.DataFrame:
    unknown = {c.removeprefix(prefix) for c in games.filter(regex=f"^{prefix}")} - set(
        labels
    )
    if unknown:
        raise ValueError(f"缺少中文名稱：{sorted(unknown)}")
    rows = []
    for key, label in labels.items():
        members = games[games[f"{prefix}{key}"] == 1]
        share = members["release_share"].dropna()
        months = members.loc[
            members["twitch_months_observed"] == 13, "twitch_months_in_top200"
        ]
        rows.append(
            {
                "category": key,
                "label": label,
                "games": len(members),
                "too_few": int(len(members) < MIN_GAMES),
                "release_listed_games": len(share),
                "release_share_p25": share.quantile(0.25),
                "release_share_median": share.median(),
                "release_share_p75": share.quantile(0.75),
                "months_games": len(months),
                "months_median": months.median(),
                "months_mean": months.mean(),
                "months_p75": months.quantile(0.75),
            }
        )
    return pd.DataFrame(rows)


def omitted(table: pd.DataFrame) -> str:
    small = table[table["too_few"] == 1]
    names = "、".join(f"{r.label} {r.games}" for r in small.itertuples())
    return f"少於 {MIN_GAMES} 款不畫：{names}。一款遊戲可屬於多個類別。"


def share_chart(table: pd.DataFrame, name: str, kind: str, overall: float) -> None:
    rows = table[table["too_few"] == 0].sort_values("release_share_median")
    figure, axis = plt.subplots(
        figsize=(8.4, 1.8 + 0.3 * len(rows)), layout="constrained"
    )
    y = range(len(rows))
    axis.hlines(y, rows["release_share_p25"], rows["release_share_p75"], color=BLUE,
                alpha=0.3, linewidth=5, label="四分位範圍")  # fmt: skip
    axis.scatter(
        rows["release_share_median"], y, color=BLUE, s=45, zorder=3, label="中位數"
    )
    axis.axvline(overall, color=MUTED, linewidth=1, linestyle="--", label="全體中位數")
    axis.set_yticks(
        y,
        [f"{r.label}（{r.release_listed_games}/{r.games}）" for r in rows.itertuples()],
    )
    axis.set_xscale("log")
    axis.set_xticks([0.001, 0.002, 0.005, 0.01, 0.02])
    axis.xaxis.set_major_formatter(percent)
    axis.xaxis.set_minor_formatter(plt.NullFormatter())
    axis.set_xlabel("發售當月觀眾占比（對數尺度）")
    axis.grid(axis="y", visible=False)
    figure.legend(loc="outside upper right", ncols=3, fontsize=9)
    top = rows.iloc[-1]
    save_figure(
        figure,
        name,
        f"各{kind}發售當月熱度：{top['label']}的中位數最高",
        "括號是「發售當月在榜款數／總款數」，占比只用在榜的遊戲計算。" + omitted(table),
    )


def months_chart(table: pd.DataFrame, name: str, kind: str, overall: float) -> None:
    rows = table[table["too_few"] == 0].sort_values(
        ["months_median", "months_mean", "category"]
    )
    figure, axis = plt.subplots(
        figsize=(8.4, 1.8 + 0.3 * len(rows)), layout="constrained"
    )
    y = range(len(rows))
    bars = axis.barh(y, rows["months_median"], color=BLUE, height=0.65)
    axis.bar_label(bars, fmt="%g", padding=3, fontsize=9, color=MUTED)
    axis.set_yticks(y, [f"{r.label}（{r.months_games}）" for r in rows.itertuples()])
    axis.set_xlabel("在榜月數中位數（相對月份 0–12）")
    axis.xaxis.set_major_formatter(plain)
    axis.set_xlim(0, max(4, rows["months_median"].max() + 0.5))
    axis.grid(axis="y", visible=False)
    low, high = rows["months_median"].min(), rows["months_median"].max()
    save_figure(
        figure,
        name,
        f"各{kind}在榜月數中位數都在 {low:g}–{high:g} 個月",
        f"全體中位數 {overall:g} 個月。括號是榜單完整涵蓋 0–12 個月的款數。"
        "中位數相同時，依平均在榜月數排序。" + omitted(table),
    )


def hype_chart(games: pd.DataFrame) -> None:
    with_hype = games[games["hypes"].notna()]
    rows = with_hype.dropna(subset=["release_share"])
    rho = rows[["hypes", "release_share"]].rank().corr().iloc[0, 1]
    save_table(
        pd.DataFrame(
            [
                {
                    "games": len(games),
                    "games_with_hypes": len(with_hype),
                    "hypes_ratio": len(with_hype) / len(games),
                    "games_in_correlation": len(rows),
                    "spearman": rho,
                }
            ]
        ),
        "igdb_hypes",
    )
    figure, axis = plt.subplots(figsize=(8.4, 5.6), layout="constrained")
    axis.scatter(
        rows["hypes"], rows["release_share"], s=14, color=BLUE, alpha=0.5, linewidths=0
    )
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.xaxis.set_major_formatter(plain)
    axis.yaxis.set_major_formatter(percent)
    axis.set_xlabel("發售前期待度 hypes（對數尺度）")
    axis.set_ylabel("發售當月觀眾占比（對數尺度）")
    save_figure(
        figure,
        "igdb_hypes",
        f"期待度愈高，發售當月熱度傾向愈高（Spearman {rho:.2f}）",
        f"有期待度的遊戲 {len(with_hype):,}/{len(games):,} 款（{len(with_hype) / len(games):.0%}）；"
        f"其中發售當月在榜、納入計算的 {len(rows):,} 款。",
    )


def run(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    release = panel[panel["month_offset"] == 0].set_index("igdb_id")[
        "Avg_viewers_share"
    ]
    games = games.assign(release_share=games["igdb_id"].map(release))
    overall_share = games["release_share"].median()
    overall_months = games.loc[
        games["twitch_months_observed"] == 13, "twitch_months_in_top200"
    ].median()
    for prefix, labels, stem, kind in (
        ("genre_", GENRES, "igdb_genre", "類型"),
        ("theme_", THEMES, "igdb_theme", "題材"),
    ):
        table = category_table(games, prefix, labels)
        save_table(table, stem)
        share_chart(table, f"{stem}_share", kind, overall_share)
        months_chart(table, f"{stem}_months", kind, overall_months)
    hype_chart(games)
