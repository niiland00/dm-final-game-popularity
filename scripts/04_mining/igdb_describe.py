"""IGDB 類型、題材、發售前期待度與 Twitch 熱度的關係。"""

import matplotlib.pyplot as plt
import pandas as pd
from plot import (
    BLUE,
    MUTED,
    plain,
    save_figure,
    save_table,
    share_ticks,
)
from samples import fully_observed, quartiles

# 實際用來算統計的款數少於這個數，該類別不畫進那張圖；CSV 仍保留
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
MODES = {
    "battle_royale": "大逃殺",
    "co_operative": "合作",
    "massively_multiplayer_online_mmo": "大型多人線上",
    "multiplayer": "多人",
    "single_player": "單人",
    "split_screen": "分割畫面",
}
PERSPECTIVES = {
    "auditory": "聽覺",
    "bird_view_isometric": "俯瞰／等角",
    "first_person": "第一人稱",
    "side_view": "側視",
    "text": "文字",
    "third_person": "第三人稱",
    "virtual_reality": "虛擬實境",
}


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
        channels = members["release_channels_share"].dropna()
        months = fully_observed(members)["twitch_months_in_top200"]
        rows.append(
            {
                "category": key,
                "label": label,
                "games": len(members),
                "release_listed_games": len(share),
                "release_listed_ratio": len(share) / len(members),
                "release_share_p25": share.quantile(0.25),
                "release_share_median": share.median(),
                "release_share_p75": share.quantile(0.75),
                "release_channels_games": len(channels),
                **{
                    f"release_channels_{stat}": value
                    for stat, value in quartiles(channels).items()
                },
                "months_games": len(months),
                "months_median": months.median(),
                "months_mean": months.mean(),
                "months_p75": months.quantile(0.75),
            }
        )
    return pd.DataFrame(rows)


def omitted(table: pd.DataFrame, column: str) -> str:
    small = table[table[column] < MIN_GAMES]
    names = "、".join(f"{r.label} {getattr(r, column)}" for r in small.itertuples())
    return f"用來計算的款數少於 {MIN_GAMES} 不畫：{names}。一款遊戲可屬於多個類別。"


def share_chart(
    table: pd.DataFrame, name: str, kind: str, overall: float, *, channels: bool = False
) -> None:
    metric = "release_channels" if channels else "release_share"
    count = "release_channels_games" if channels else "release_listed_games"
    label = "頻道占比" if channels else "觀眾占比"
    rows = table[table[count] >= MIN_GAMES].sort_values(f"{metric}_median")
    figure, axis = plt.subplots(
        figsize=(8.4, 1.8 + 0.3 * len(rows)), layout="constrained"
    )
    y = range(len(rows))
    axis.hlines(y, rows[f"{metric}_p25"], rows[f"{metric}_p75"], color=BLUE,
                alpha=0.3, linewidth=5, label="四分位範圍")  # fmt: skip
    axis.scatter(
        rows[f"{metric}_median"], y, color=BLUE, s=45, zorder=3, label="中位數"
    )
    axis.axvline(overall, color=MUTED, linewidth=1, linestyle="--", label="全體中位數")
    axis.set_yticks(
        y,
        [
            f"{r.label}（{getattr(r, count)}/{r.games}，{getattr(r, count) / r.games:.0%}）"
            for r in rows.itertuples()
        ],
    )
    axis.set_xscale("log")
    share_ticks(axis.xaxis, [0.0005, 0.001, 0.002, 0.005, 0.01])
    axis.set_xlabel(f"發售當月{label}（對數尺度）")
    axis.grid(axis="y", visible=False)
    figure.legend(loc="outside upper right", ncols=3, fontsize=9)
    top = rows.iloc[-1]
    save_figure(
        figure,
        name,
        f"各{kind}發售當月{label if channels else '熱度'}：{top['label']}的中位數最高",
        "括號是「發售當月在榜款數／總款數，在榜比例」，占比只用在榜的遊戲計算。"
        + omitted(table, count),
    )


def months_chart(table: pd.DataFrame, name: str, kind: str, overall: float) -> None:
    rows = table[table["months_games"] >= MIN_GAMES].sort_values(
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
        "中位數相同時，依平均在榜月數排序。" + omitted(table, "months_games"),
    )


def hype_chart(games: pd.DataFrame) -> None:
    with_hype = games[games["hypes"].notna()]
    rows = with_hype.dropna(subset=["release_share"])
    rho = rows[["hypes", "release_share"]].rank().corr().iloc[0, 1]
    # IGDB 的 hypes 最小值是 1，空值可能代表 0
    filled = games.fillna({"hypes": 0}).dropna(subset=["release_share"])
    rho_filled = filled[["hypes", "release_share"]].rank().corr().iloc[0, 1]
    save_table(
        pd.DataFrame(
            [
                {
                    "games": len(games),
                    "games_with_hypes": len(with_hype),
                    "hypes_ratio": len(with_hype) / len(games),
                    "games_in_correlation": len(rows),
                    "spearman": rho,
                    "games_missing_as_zero": len(filled),
                    "spearman_missing_as_zero": rho_filled,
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
    share_ticks(axis.yaxis, [0.0002, 0.0005, 0.001, 0.01, 0.1])
    axis.set_xlabel("發售前期待度 hypes（對數尺度）")
    axis.set_ylabel("發售當月觀眾占比（對數尺度）")
    save_figure(
        figure,
        "igdb_hypes",
        f"期待度與發售當月觀眾占比（Spearman {rho:.2f}）",
        f"有期待度的遊戲 {len(with_hype):,}/{len(games):,} 款（{len(with_hype) / len(games):.0%}）；"
        f"其中發售當月在榜、納入計算的 {len(rows):,} 款。\n"
        f"IGDB 的期待度最小值是 1，空值可能代表 0；空值當 0 重算，Spearman {rho_filled:.2f}（{len(filled):,} 款）。",
    )


def run(games: pd.DataFrame, panel: pd.DataFrame) -> None:
    release = panel[panel["month_offset"] == 0].set_index("igdb_id")
    games = games.assign(
        release_share=games["igdb_id"].map(release["Avg_viewers_share"]),
        release_channels_share=games["igdb_id"].map(release["Avg_channels_share"]),
    )
    overall_share = games["release_share"].median()
    overall_channels = games["release_channels_share"].median()
    overall_months = fully_observed(games)["twitch_months_in_top200"].median()
    for prefix, labels, stem, kind in (
        ("genre_", GENRES, "igdb_genre", "類型"),
        ("theme_", THEMES, "igdb_theme", "題材"),
    ):
        table = category_table(games, prefix, labels)
        save_table(table, stem)
        share_chart(table, f"{stem}_share", kind, overall_share)
        share_chart(
            table, f"{stem}_channels_share", kind, overall_channels, channels=True
        )
        months_chart(table, f"{stem}_months", kind, overall_months)
    hype_chart(games)
