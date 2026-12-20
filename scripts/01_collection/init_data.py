"""把分析要用的原始資料抓到 data/raw/。

已經有的檔案會跳過，中斷後重跑就會接著抓。

用法：
    uv run scripts/01_collection/init_data.py
"""

import io
import os
import subprocess
import sys
import zipfile
from functools import cache, partial
from pathlib import Path

import requests
from dotenv import load_dotenv
from mapping import OVERRIDES, STUDY_END, STUDY_START, read_table
from twitch_auth import KEYS

ROOT = Path(__file__).parents[2]
SCRIPTS = Path(__file__).parent
RAW = ROOT / "data" / "raw"
TWITCH_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "rankirsh/evolution-of-top-games-on-twitch?datasetVersionNumber=17"
)


def run_script(name: str, output: Path, *args: str) -> None:
    command = [sys.executable, str(SCRIPTS / name), *args, "-o", str(output)]
    result = subprocess.run(command, check=False)
    if result.returncode:
        sys.exit(result.returncode)


@cache
def twitch_archive() -> bytes:
    resp = requests.get(TWITCH_URL, timeout=120)
    resp.raise_for_status()
    return resp.content


def fetch_twitch(member: str, output: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(twitch_archive())) as archive:
        output.write_bytes(archive.read(member))


def fetch_steam(output: Path) -> None:
    run_script("steam_games_to_csv.py", output)


def require_keys() -> None:
    if not all(os.environ.get(key) for key in KEYS):
        sys.exit(
            "抓 IGDB 與 Twitch 分類編號需要 Twitch 的 API 金鑰：把 .env.example "
            "複製成 .env，填好後重跑。申請方式見 README。"
        )


def fetch_igdb(output: Path) -> None:
    require_keys()
    listed = read_table(OVERRIDES)["igdb_id"].unique()
    run_script(
        "igdb_games_to_csv.py",
        output,
        "--start",
        STUDY_START,
        "--end",
        STUDY_END,
        *(f"--id={i}" for i in listed),
    )


def fetch_categories(output: Path) -> None:
    require_keys()
    run_script("twitch_categories_to_csv.py", output)


def fetch_steamcharts(output: Path) -> None:
    print("第一次約需 30 分鐘", flush=True)
    run_script("steamcharts_to_csv.py", output)


def fetch_reviews(output: Path) -> None:
    print("第一次約需 20 分鐘", flush=True)
    run_script("steam_reviews_to_csv.py", output)


def main() -> None:
    load_dotenv(ROOT / ".env")
    RAW.mkdir(parents=True, exist_ok=True)
    for name, fetch in (
        ("twitch_top_games_monthly.csv", partial(fetch_twitch, "Twitch_game_data.csv")),
        (
            "twitch_global_monthly.csv",
            partial(fetch_twitch, "Twitch_global_data.csv"),
        ),
        ("steam_games.csv", fetch_steam),
        ("igdb_games_2016_2023.csv", fetch_igdb),
        ("twitch_categories.csv", fetch_categories),
        ("steamcharts_first_12_months.csv", fetch_steamcharts),
        ("steam_reviews_monthly.csv", fetch_reviews),
    ):
        target = RAW / name
        if target.exists():
            print(f"已有 {name}，跳過", flush=True)
            continue
        print(f"抓取 {name}", flush=True)
        # 抓完才改成正式檔名，中斷時不會把半份檔案當成已完成
        part = target.with_suffix(".part")
        fetch(part)
        part.replace(target)


if __name__ == "__main__":
    main()
