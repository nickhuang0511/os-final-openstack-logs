"""
下載並解壓縮 Loghub OpenStack 原始資料到 data/raw/

執行方式（在專案根目錄）：
    python scripts/download_data.py

原始資料不放進 repo（老師規定不重新散布大型原始資料），請一律從官方來源下載。
來源：Loghub（https://github.com/logpai/loghub），Zenodo record 8196385。
"""

import tarfile
import urllib.request
from pathlib import Path

URL = "https://zenodo.org/records/8196385/files/OpenStack.tar.gz?download=1"
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
ARCHIVE = ROOT / "data" / "OpenStack.tar.gz"
EXPECTED = ["openstack_normal1.log", "openstack_normal2.log",
            "openstack_abnormal.log", "anomaly_labels.txt"]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if all((RAW_DIR / f).exists() for f in EXPECTED):
        print("原始資料已存在，略過下載。")
        return
    if not ARCHIVE.exists():
        print(f"下載中：{URL}")
        urllib.request.urlretrieve(URL, ARCHIVE)
    with tarfile.open(ARCHIVE) as tar:
        tar.extractall(RAW_DIR, filter="data")
    missing = [f for f in EXPECTED if not (RAW_DIR / f).exists()]
    if missing:
        raise SystemExit(f"解壓縮後缺少檔案：{missing}")
    for f in EXPECTED:
        print(f"{f:28s} {(RAW_DIR / f).stat().st_size / 1e6:6.1f} MB")


if __name__ == "__main__":
    main()
