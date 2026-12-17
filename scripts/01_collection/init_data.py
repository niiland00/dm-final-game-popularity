"""把分析要用的四份原始資料抓到 data/raw/。

已經有的檔案會跳過，中斷後重跑就會接著抓。

用法：
    uv run scripts/01_collection/init_data.py
"""

import io
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).parents[2]
SCRIPTS = Path(__file__).parent
RAW = ROOT / "data" / "raw"
TWITCH_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "rankirsh/evolution-of-top-games-on-twitch?datasetVersionNumber=17"
)
IGDB_KEYS = ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET")


def run_script(name: str, output: Path, *args: str) -> None:
    command = [sys.executable, str(SCRIPTS / name), *args, "-o", str(output)]
    result = subprocess.run(command, check=False)
    if result.returncode:
        sys.exit(result.returncode)


def fetch_twitch(output: Path) -> None:
    resp = requests.get(TWITCH_URL, timeout=120)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as archive:
        output.write_bytes(archive.read("Twitch_game_data.csv"))


def fetch_steam(output: Path) -> None:
    run_script("steam_games_to_csv.py", output)


def fetch_igdb(output: Path) -> None:
    if not all(os.environ.get(key) for key in IGDB_KEYS):
        sys.exit(
            "抓 IGDB 需要 Twitch 的 API 金鑰：把 .env.example 複製成 .env，"
            "填好後重跑。申請方式見 README。"
        )
    run_script(
        "igdb_games_to_csv.py", output, "--start", "2016-01-01", "--end", "2024-01-01"
    )


def fetch_steamcharts(output: Path) -> None:
    print("第一次約需 60 分鐘", flush=True)
    run_script("steamcharts_to_csv.py", output)


def main() -> None:
    load_dotenv(ROOT / ".env")
    RAW.mkdir(parents=True, exist_ok=True)
    for name, fetch in (
        ("twitch_top_games_monthly.csv", fetch_twitch),
        ("steam_games.csv", fetch_steam),
        ("igdb_games_2016_2023.csv", fetch_igdb),
        ("steamcharts_first_3_months.csv", fetch_steamcharts),
    ):
        target = RAW / name
        if target.exists():
            print(f"已有 {name}，跳過", flush=True)
            continue
        print(f"抓取 {name}", flush=True)
        # 抓完才改成正式檔名，中斷時不會把半份檔案當成已完成
        partial = target.with_suffix(".part")
        fetch(partial)
        partial.replace(target)


if __name__ == "__main__":
    main()
