import argparse
import re
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd

# 五個群別的總款數（用來計算各群基準率與 Lift）
GROUP_COUNTS = {
    "never_listed": 110,
    "only_1m": 620,
    "short_lived": 466,
    "multi_month": 143,
    "high_share_resident": 42,
}

GROUP_LABELS_ZH = {
    "never_listed": "從未上榜",
    "only_1m": "只上榜 1 個月",
    "short_lived": "短暫上榜",
    "multi_month": "多月在榜",
    "high_share_resident": "高占比常駐",
}

GROUP_COLORS = {
    "never_listed": "#7f7f7f",
    "only_1m": "#1f77b4",
    "short_lived": "#ff7f0e",
    "multi_month": "#2ca02c",
    "high_share_resident": "#d62728",
}

RULE_PATTERN = re.compile(
    r"^\s*(\d+)\.\s+(.+?)\s+(\d+)\s+==>\s+group=(\S+)\s+(\d+)\s+conf:\(([\d.]+)\)"
)


def setup_chinese_font():
    """沿用專題慣用的正體中文字型順序。"""
    candidates = [
        "Microsoft JhengHei",
        "Noto Sans TC",
        "Noto Sans CJK TC",
        "PingFang TC",
    ]
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for font in candidates:
        if font in installed:
            plt.rcParams["font.sans-serif"] = [font]
            plt.rcParams["axes.unicode_minus"] = False
            return
    print("警告：找不到預設正體中文字型，圖表中文可能顯示為方框。")


def parse_weka_apriori(txt_path: Path) -> tuple[str, int, pd.DataFrame]:
    text = txt_path.read_text(encoding="utf-8", errors="replace")

    rel_match = re.search(r"^Relation:\s+(\S+)", text, re.MULTILINE)
    inst_match = re.search(r"^Instances:\s+(\d+)", text, re.MULTILINE)
    relation = rel_match.group(1) if rel_match else txt_path.stem
    total_instances = int(inst_match.group(1)) if inst_match else sum(GROUP_COUNTS.values())

    rows = []
    for line in text.splitlines():
        m = RULE_PATTERN.match(line)
        if not m:
            continue
        rank = int(m.group(1))
        antecedent = m.group(2).strip()
        ant_count = int(m.group(3))
        group = m.group(4).strip()
        joint_count = int(m.group(5))

        support = joint_count / total_instances
        confidence = joint_count / ant_count
        baseline = GROUP_COUNTS.get(group, 1) / total_instances
        lift = confidence / baseline

        rows.append(
            {
                "rank": rank,
                "antecedent": antecedent,
                "group": group,
                "group_zh": GROUP_LABELS_ZH.get(group, group),
                "ant_count": ant_count,
                "joint_count": joint_count,
                "support": support,
                "confidence": confidence,
                "baseline": baseline,
                "lift": lift,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError(f"在 {txt_path} 裡找不到符合格式的 Weka Apriori 規則。")
    return relation, total_instances, df


def shorten_rule(antecedent: str, group_zh: str) -> str:
    items = [tok.replace("=yes", "").replace("hypes_level=", "hypes:") for tok in antecedent.split()]
    return f"{' + '.join(items)} → {group_zh}"


def plot_scatter(df: pd.DataFrame, relation: str, out_png: Path):
    setup_chinese_font()
    fig, ax = plt.subplots(figsize=(10, 6.5), dpi=180)

    # 偵測支持度是否被鎖在單一數值（例如 -U 0.02 造成全部都是 28 筆）
    single_support = df["support"].nunique() <= 1

    if single_support:
        # 支持度全部相同時，改畫「X = 提升度 (Lift)、Y = 信賴度 (%)」，避免點全部擠成一條直線
        for g, sub in df.groupby("group"):
            ax.scatter(
                sub["lift"],
                sub["confidence"] * 100,
                s=42,
                alpha=0.78,
                color=GROUP_COLORS.get(g, "#333333"),
                edgecolors="white",
                linewidths=0.4,
                label=f"{GROUP_LABELS_ZH.get(g, g)} ({len(sub)})",
            )
        ax.axvline(1.0, color="#888888", linestyle="--", linewidth=1, label="Lift = 1（無關基準線）")
        ax.set_xlabel("提升度（Lift）", fontsize=11)
        ax.set_ylabel("信賴度（Confidence, %）", fontsize=11)
        x_col = "lift"
        x_scale = 1.0
        subtitle = f"共 {len(df)} 條規則（支持度皆為 {df['support'].iloc[0]*100:.2f}%，改以 Lift 展開）"
        ax.legend(title="熱度群別", frameon=True, loc="upper left", fontsize=9)
    else:
        # 支持度有變化時，完全比照組員畫「X = 支持度 (%)、Y = 信賴度 (%)、顏色 = Lift」
        sc = ax.scatter(
            df["support"] * 100,
            df["confidence"] * 100,
            c=df["lift"],
            cmap="viridis",
            s=36,
            alpha=0.8,
            edgecolors="white",
            linewidths=0.3,
        )
        cbar = fig.colorbar(sc, ax=ax)
        cbar.set_label("提升度（Lift）", fontsize=10)
        ax.set_xlabel("支持度（Support, %）", fontsize=11)
        ax.set_ylabel("信賴度（Confidence, %）", fontsize=11)
        x_col = "support"
        x_scale = 100.0
        subtitle = f"共 {len(df)} 條規則（Weka Apriori CAR 模式）"

    # 標出提升度最高的前 5 條規則
    top5 = df.sort_values(["lift", "confidence"], ascending=False).head(5).reset_index(drop=True)
    legend_lines = ["【Lift 前 5 名代表規則】"]
    for i, row in top5.iterrows():
        num = i + 1
        x_val = row[x_col] * x_scale
        y_val = row["confidence"] * 100
        ax.scatter(x_val, y_val, s=110, facecolors="none", edgecolors="black", linewidths=1.3, zorder=5)
        ax.annotate(
            str(num),
            (x_val, y_val),
            xytext=(6, 5),
            textcoords="offset points",
            fontsize=9,
            fontweight="bold",
            bbox=dict(boxstyle="circle,pad=0.2", fc="white", ec="black", lw=0.8),
            zorder=6,
        )
        legend_lines.append(
            f"{num}. {shorten_rule(row['antecedent'], row['group_zh'])} "
            f"(Conf={y_val:.1f}%, Lift={row['lift']:.2f})"
        )

    title_tag = "期待度空值當 0" if "zero" in relation else "期待度空值維持缺值"
    ax.set_title(f"Weka 關聯規則分布圖（{title_tag}）\n{subtitle}", fontsize=13, pad=12)
    ax.grid(True, linestyle=":", alpha=0.5)

    # 把前 5 條規則清單放在圖表下方
    fig.text(
        0.06,
        0.01,
        "\n".join(legend_lines),
        fontsize=8.5,
        va="bottom",
        ha="left",
        bbox=dict(boxstyle="round,pad=0.4", fc="#f8f9fa", ec="#cccccc"),
    )
    plt.tight_layout(rect=[0, 0.22, 1, 1])
    fig.savefig(out_png, dpi=180)
    plt.close(fig)
    print(f"已輸出圖表：{out_png}")


def main():
    parser = argparse.ArgumentParser(description="解析 Weka Apriori 輸出並繪製關聯規則散佈圖")
    parser.add_argument("txt_file", type=Path, help="Weka 存出的 Apriori .txt 檔案路徑")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("results/rules"),
        help="輸出圖表與 CSV 的資料夾（預設 results/rules）",
    )
    args = parser.parse_args()

    relation, total_instances, df = parse_weka_apriori(args.txt_file)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    tag = "hypes_zero" if "zero" in relation else "hypes_missing"
    out_csv = args.out_dir / f"weka_rules_{tag}.csv"
    out_png = args.out_dir / f"weka_rules_scatter_{tag}.png"

    df.sort_values(["lift", "confidence"], ascending=False).to_csv(
        out_csv, index=False, encoding="utf-8-sig"
    )
    print(f"已解析 {len(df)} 條規則（樣本數 {total_instances}），已輸出 CSV：{out_csv}")
    plot_scatter(df, relation, out_png)


if __name__ == "__main__":
    main()