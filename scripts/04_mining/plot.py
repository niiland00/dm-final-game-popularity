"""各分析共用的圖表樣式與輸出。"""

import textwrap
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import to_rgb
from matplotlib.ticker import FuncFormatter, NullFormatter

RESULTS = Path(__file__).parents[2] / "results"
# setup() 指定的輸出資料夾；沒呼叫就存檔會直接出錯
OUT: Path | None = None

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
FONTS = ["Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC", "PingFang TC"]

percent = FuncFormatter(lambda value, _: f"{value * 100:g}%")
plain = FuncFormatter(lambda value, _: f"{value:g}")


def setup(name: str) -> None:
    """套用樣式，之後的圖表寫到 results/<name>/。"""
    global OUT
    OUT = RESULTS / name
    installed = {font.name for font in font_manager.fontManager.ttflist}
    family = next((name for name in FONTS if name in installed), None)
    if family is None:
        raise SystemExit(
            f"找不到正體中文字型，請安裝其中一種後重跑：{'、'.join(FONTS)}"
        )
    # 缺字只會發出警告並畫成方塊，改成直接失敗
    warnings.filterwarnings("error", message="Glyph .* missing")
    plt.rcParams.update(
        {
            "font.family": family,
            "axes.unicode_minus": False,
            "font.size": 11,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": AXIS,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": GRID,
            "lines.linewidth": 2,
            "legend.frameon": False,
            "figure.dpi": 150,
        }
    )


def tint(color: str, strength: float) -> tuple[float, float, float]:
    """strength 0 是白、1 是原色，用來表達由淺到深的量。"""
    return tuple(1 - strength * (1 - channel) for channel in to_rgb(color))


def share_ticks(axis, ticks: list[float]) -> None:
    """對數占比軸只標指定的刻度。"""
    axis.set_ticks(ticks)
    axis.set_major_formatter(percent)
    axis.set_minor_formatter(NullFormatter())


def save_figure(figure, name: str, title: str, note: str) -> None:
    """加上標題與圖說後存成 PNG。圖說一個全形字算一格，依圖寬換行。"""
    width = int(figure.get_figwidth() * 72 / 9.5)
    lines = [
        wrapped for line in note.split("\n") for wrapped in textwrap.wrap(line, width)
    ]
    height = figure.get_figheight()
    extra = (len(lines) * 0.19 + 0.2) / height
    figure.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold")
    figure.text(
        0.01, -extra, "\n".join(lines), fontsize=9, color=MUTED, va="bottom", ha="left"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUT / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(figure)


def save_table(table: pd.DataFrame, name: str, float_format: str = "%.6g") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(
        OUT / f"{name}.csv",
        index=False,
        encoding="utf-8-sig",
        float_format=float_format,
        lineterminator="\n",
    )
