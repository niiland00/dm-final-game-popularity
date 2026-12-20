"""跑完前處理與轉換：data/raw/ → data/processed/。

用法：
    uv run scripts/02_preprocessing/run.py
"""

import sys
from pathlib import Path

SCRIPTS = Path(__file__).parents[1]
sys.path[:0] = [str(SCRIPTS / "01_collection"), str(SCRIPTS / "03_transformation")]

from clean import clean_all
from tables import build_tables

PROCESSED = SCRIPTS.parent / "data" / "processed"


def main() -> None:
    # 遊戲名稱有中文 Windows 的 cp950 輸出不了的字元
    sys.stdout.reconfigure(errors="replace")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    cleaned = clean_all()
    outputs = {f"{name}_clean": table for name, table in cleaned.items()}
    outputs |= build_tables(cleaned)
    for name, table in outputs.items():
        # utf-8-sig：Excel 開啟不會亂碼
        table.to_csv(PROCESSED / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"輸出 {name}.csv：{len(table)} 列、{table.shape[1]} 欄")


if __name__ == "__main__":
    main()
