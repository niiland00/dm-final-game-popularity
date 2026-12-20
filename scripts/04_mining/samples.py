"""各分析共用的樣本條件。"""

import pandas as pd

# 相對月份 0–12
WINDOW_MONTHS = 13


def fully_observed(games: pd.DataFrame) -> pd.DataFrame:
    """榜單完整涵蓋相對月份 0–12 的遊戲；涵蓋不完整的，在榜月數與高峰會被低估。"""
    return games[games["twitch_months_observed"] == WINDOW_MONTHS]
