"""
步驟 1：解析 OpenStack 原始日誌，輸出結構化表格 data/processed/events.csv

執行方式（在專案根目錄）：
    python -m src.parse

每一行原始日誌長這樣：
    nova-api.log.1.2017-05-16_13:53:08 2017-05-16 00:00:00.008 25746 INFO nova.osapi_compute.wsgi.server [req-... ...] 10.11.10.1 "GET /v2/..." status: 200 len: 1893 time: 0.2477829
    └─ 來源檔名 ───────────────────┘ └─ 日期 ─┘ └─ 時間 ────┘ └PID┘ └等級┘ └─ 元件 ────────────────────┘ └─ request ─┘ └─ 訊息 ─────

輸出欄位：
    scenario      情境：normal1 / normal2 / abnormal
    line_no       在原始檔中的行號（方便回頭查原文）
    service       服務：nova-api / nova-compute / nova-scheduler
    timestamp     時間戳
    pid           行程 ID
    level         等級：INFO / WARNING / ERROR / CRITICAL
    component     元件名稱，例如 nova.compute.manager
    request_id    request ID（req-xxxx），沒有就留空
    instance_id   VM 的 instance ID，沒有就留空
    http_status   API 回應狀態碼（只有 API 請求才有）
    response_time API 回應時間，單位：秒（只有 API 請求才有）
    message       訊息內容
    is_anomalous_vm  這一行所屬的 VM 是否在標籤檔中（只對 abnormal 情境有意義）
"""

import re
from pathlib import Path

import pandas as pd

# 專案根目錄 = 這支程式所在資料夾（src）的上一層，用相對路徑，換電腦也能跑
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"

LOG_FILES = {
    "normal1": "openstack_normal1.log",
    "normal2": "openstack_normal2.log",
    "abnormal": "openstack_abnormal.log",
}
LABEL_FILE = "anomaly_labels.txt"

# 主要格式：來源檔名 日期 時間 PID 等級 元件 [其餘內容]
# 其餘內容可能是空的（少數 ERROR 行只有開頭，沒有訊息）
LINE_RE = re.compile(
    r"^(?P<logfile>\S+) "
    r"(?P<date>\d{4}-\d{2}-\d{2}) (?P<time>\d{2}:\d{2}:\d{2}\.\d+) "
    r"(?P<pid>\d+) (?P<level>[A-Z]+) (?P<component>\S+)"
    r"(?: (?P<rest>.*))?$"
)
# 開頭的 [req-xxxx ...] 區塊
REQ_RE = re.compile(r"^\[(?P<req>req-[0-9a-f-]+)?[^\]]*\]\s*")
# [instance: xxxx]
INSTANCE_RE = re.compile(r"\[instance: (?P<inst>[0-9a-f-]{36})\]")
# API 請求的狀態碼和回應時間
HTTP_RE = re.compile(r"status: (?P<status>\d{3}) len: \d+ time: (?P<time>[\d.]+)")


def load_labels(path: Path) -> set[str]:
    """讀標籤檔：只保留長得像 UUID 的行（第一行是說明文字）。"""
    uuid_re = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    lines = path.read_text().splitlines()
    return {line.strip() for line in lines if uuid_re.match(line.strip())}


def parse_line(line: str) -> dict | None:
    """把一行日誌拆成欄位；格式不符就回傳 None。"""
    m = LINE_RE.match(line)
    if not m:
        return None

    rest = m.group("rest") or ""
    request_id = None
    req_m = REQ_RE.match(rest)
    if req_m:
        request_id = req_m.group("req")
        rest = rest[req_m.end():]  # 去掉 [req-...] 區塊，剩下的才是訊息

    inst_m = INSTANCE_RE.search(rest)
    http_m = HTTP_RE.search(rest)

    return {
        "service": m.group("logfile").split(".log")[0],
        "timestamp": f"{m.group('date')} {m.group('time')}",
        "pid": int(m.group("pid")),
        "level": m.group("level"),
        "component": m.group("component"),
        "request_id": request_id,
        "instance_id": inst_m.group("inst") if inst_m else None,
        "http_status": int(http_m.group("status")) if http_m else None,
        "response_time": float(http_m.group("time")) if http_m else None,
        "message": rest.strip(),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    missing = [f for f in [*LOG_FILES.values(), LABEL_FILE] if not (RAW_DIR / f).exists()]
    if missing:
        raise SystemExit(f"找不到原始資料：{missing}\n請先執行 python scripts/download_data.py")
    labels = load_labels(RAW_DIR / LABEL_FILE)
    print(f"標籤檔：{len(labels)} 個故障 VM")

    rows, bad_lines = [], []
    for scenario, filename in LOG_FILES.items():
        n_ok = 0
        with open(RAW_DIR / filename, encoding="utf-8", errors="replace") as f:
            for line_no, line in enumerate(f, start=1):
                rec = parse_line(line.rstrip("\n"))
                if rec is None:
                    bad_lines.append((scenario, line_no, line[:120]))
                    continue
                rec["scenario"] = scenario
                rec["line_no"] = line_no
                rows.append(rec)
                n_ok += 1
        print(f"{filename}: 解析成功 {n_ok:,} 行")

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["is_anomalous_vm"] = (df["scenario"] == "abnormal") & df["instance_id"].isin(labels)

    cols = ["scenario", "line_no", "service", "timestamp", "pid", "level", "component",
            "request_id", "instance_id", "http_status", "response_time", "message", "is_anomalous_vm"]
    df = df[cols]
    out_path = OUT_DIR / "events.csv"
    df.to_csv(out_path, index=False)

    print(f"\n無法解析：{len(bad_lines)} 行")
    for b in bad_lines[:5]:
        print("  ", b)
    print(f"已輸出 {out_path.relative_to(ROOT)}，共 {len(df):,} 行")


if __name__ == "__main__":
    main()
