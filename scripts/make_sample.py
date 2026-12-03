"""
從原始資料擷取一小段樣本到 data/sample/，方便不下載完整資料就能看格式、跑測試。

執行方式（在專案根目錄，需先執行 scripts/download_data.py）：
    python scripts/make_sample.py

樣本是真實資料的「前 N 行」，只用來展示格式與測試解析程式；
報告中的所有數字與圖表都來自完整資料，不是這份樣本。
"""

import shutil
from pathlib import Path

N_LINES = 300
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SAMPLE_DIR = ROOT / "data" / "sample"
LOGS = ["openstack_normal1.log", "openstack_normal2.log", "openstack_abnormal.log"]


def main() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    for name in LOGS:
        src = RAW_DIR / name
        if not src.exists():
            raise SystemExit(f"找不到 {src}，請先執行 python scripts/download_data.py")
        with open(src, encoding="utf-8", errors="replace") as f:
            head = [next(f) for _ in range(N_LINES)]
        out = SAMPLE_DIR / name.replace(".log", "_sample.log")
        out.write_text("".join(head), encoding="utf-8")
        print(f"{out.relative_to(ROOT)}: {N_LINES} 行")
    shutil.copy(RAW_DIR / "anomaly_labels.txt", SAMPLE_DIR / "anomaly_labels.txt")
    print("data/sample/anomaly_labels.txt: 已複製")


if __name__ == "__main__":
    main()
