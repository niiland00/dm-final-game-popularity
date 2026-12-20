"""以命令列執行固定版本的 Weka。

第一次執行時下載 jar 到 data/tools/weka/ 並驗證 SHA-256。
Java 用 JAVA_HOME 指定的，沒設定就找 PATH。
"""

import functools
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import requests

TOOLS = Path(__file__).parents[2] / "data" / "tools" / "weka"
MAVEN = "https://repo1.maven.org/maven2/nz/ac/waikato/cms/weka"
# weka-stable 啟動時需要 bounce，其他相依套件這裡用不到
JARS = {
    "weka-stable/3.8.6/weka-stable-3.8.6.jar": "932ea2f342b58fe45736389e9c426d5b5955e610d1f5f6485117f532068915e9",
    "thirdparty/bounce/0.18/bounce-0.18.jar": "bffff1505335c02256b7ab2ccffbe4aa4d3ac9fe14c17557809b7c9d99d666ca",
}


def _fetch(path: str, sha256: str) -> Path:
    jar = TOOLS / Path(path).name
    if not jar.exists():
        TOOLS.mkdir(parents=True, exist_ok=True)
        response = requests.get(f"{MAVEN}/{path}", timeout=120)
        response.raise_for_status()
        jar.write_bytes(response.content)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != sha256:
        raise SystemExit(f"{jar} 的雜湊不符，刪掉後重跑")
    return jar


@functools.cache
def _command() -> tuple[str, ...]:
    home = os.environ.get("JAVA_HOME")
    java = shutil.which("java", path=str(Path(home) / "bin") if home else None)
    if java is None:
        raise SystemExit("找不到 Java，請安裝後加到 PATH 或設定 JAVA_HOME")
    jars = os.pathsep.join(str(_fetch(*item)) for item in JARS.items())
    return java, "-Dfile.encoding=UTF-8", "-cp", jars


def run(main_class: str, *args: str) -> str:
    """執行一個 Weka 類別，回傳標準輸出。"""
    done = subprocess.run(
        [*_command(), main_class, *args],
        capture_output=True,
        check=False,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        # 使用者自己裝的 Weka 套件與設定不影響結果
        env=os.environ | {"WEKA_HOME": str(TOOLS / "home")},
    )
    # Weka 出錯時常常仍回傳 0
    if done.returncode or "Exception" in done.stderr:
        raise SystemExit(f"Weka 執行失敗：{main_class}\n{done.stderr}")
    return done.stdout
