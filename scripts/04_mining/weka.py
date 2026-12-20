"""固定版本的 Weka：下載、驗證雜湊、以命令列執行。"""

import hashlib
import os
import shutil
import subprocess
from functools import cache
from pathlib import Path

import pandas as pd
import requests

TOOLS = Path(__file__).parents[2] / "data" / "tools"
MAVEN = "https://repo1.maven.org/maven2/nz/ac/waikato/cms/weka"
# 網址與 SHA-256；bounce 是 weka-stable 啟動時就要載入的相依套件
JARS = {
    f"{MAVEN}/weka-stable/3.8.6/weka-stable-3.8.6.jar": (
        "932ea2f342b58fe45736389e9c426d5b5955e610d1f5f6485117f532068915e9"
    ),
    f"{MAVEN}/thirdparty/bounce/0.18/bounce-0.18.jar": (
        "bffff1505335c02256b7ab2ccffbe4aa4d3ac9fe14c17557809b7c9d99d666ca"
    ),
}


@cache
def classpath() -> str:
    TOOLS.mkdir(parents=True, exist_ok=True)
    paths = []
    for url, digest in JARS.items():
        path = TOOLS / url.rsplit("/", 1)[1]
        if not path.exists():
            response = requests.get(url, timeout=120)
            response.raise_for_status()
            path.write_bytes(response.content)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{path} 的雜湊不符，刪掉後重跑")
        paths.append(str(path))
    return os.pathsep.join(paths)


@cache
def java() -> str:
    home = os.environ.get("JAVA_HOME")
    found = shutil.which("java", path=str(Path(home) / "bin") if home else None)
    if found is None:
        raise SystemExit("找不到 Java，安裝 JDK 17 以上並設定 PATH 或 JAVA_HOME")
    return found


def run(*arguments: str) -> str:
    """執行一個 Weka 類別，回傳標準輸出。"""
    done = subprocess.run(
        [java(), "-Dfile.encoding=UTF-8", "-cp", classpath(), *arguments],
        capture_output=True,
        check=False,
        encoding="utf-8",
        timeout=600,
    )
    # Weka 有些錯誤只寫到 stderr、結束代碼仍是 0
    if done.returncode != 0 or "Exception" in done.stderr:
        raise RuntimeError(f"Weka 執行失敗：{' '.join(arguments)}\n{done.stderr}")
    return done.stdout


def write_arff(path: Path, table: pd.DataFrame, relation: str) -> None:
    """欄名與值限 ASCII 且不含空白；類別欄位用 category 型別，缺值寫成 ?。"""
    lines = [f"@relation {relation}"]
    for name, column in table.items():
        if isinstance(column.dtype, pd.CategoricalDtype):
            kind = "{" + ",".join(column.cat.categories) + "}"
        else:
            kind = "numeric"
        lines.append(f"@attribute {name} {kind}")
    lines.append("@data")
    body = table.to_csv(
        index=False, header=False, na_rep="?", float_format="%.10g", lineterminator="\n"
    )
    path.write_text("\n".join(lines) + "\n" + body, encoding="utf-8", newline="\n")


def read_data(path: Path) -> list[list[str]]:
    """讀 Weka 輸出 ARFF 的資料列。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = lines.index("@data") + 1
    return [line.split(",") for line in lines[start:] if line]
