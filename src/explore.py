"""
步驟 2：事件模板化 + 探索性圖表
讀 data/processed/events.csv，輸出：
    data/processed/events_with_template.csv   多一欄 template（事件模板）
    data/processed/templates.csv              每個模板的出現次數
    docs/figures/01_log_levels.png ~ 04_top_templates.png

執行方式（在專案根目錄）：
    python -m src.explore
"""

import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "docs" / "figures"

# 情境的固定顏色（顏色跟著情境走，不跟排名走）
SCENARIOS = ["normal1", "normal2", "abnormal"]
COLORS = {"normal1": "#2a78d6", "normal2": "#1baf7a", "abnormal": "#eb6834"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

# ---------- 事件模板化 ----------
# 把訊息裡會變動的部分（ID、IP、路徑、數字）換成 <*>，
# 剩下固定的文字就是「事件模板」，同一種事件會得到同一個模板。
MASKS = [
    (re.compile(r'\?[^\s"]*'), "?<QUERY>"),                    # 網址後面的查詢參數（內含時間戳，每次都不同）
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "<ID>"),  # UUID
    (re.compile(r"\b[0-9a-f]{32,40}\b"), "<HEX>"),            # 32~40 位 hash（project ID、映像檔名）
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<IP>"),      # IP 位址
    (re.compile(r"(?:/[\w.\-]+)+"), "<PATH>"),                 # 路徑與網址
    (re.compile(r"\b\d+(?:\.\d+)?\b"), "<NUM>"),               # 數字
]


def to_template(msg: str) -> str:
    if not isinstance(msg, str) or not msg:
        return "<EMPTY>"
    for pat, token in MASKS:
        msg = pat.sub(token, msg)
    return re.sub(r"\s+", " ", msg).strip()


# ---------- 畫圖共用設定 ----------
def style(ax, title, xlabel=None, ylabel=None):
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=10)
    if xlabel:
        ax.set_xlabel(xlabel, color=INK2)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.set_axisbelow(True)


def main() -> None:
    FIG.mkdir(exist_ok=True)
    df = pd.read_csv(PROC / "events.csv", parse_dates=["timestamp"], low_memory=False)

    # 模板化
    df["template"] = df["message"].map(to_template)
    tmpl = (df.groupby("template").size().rename("count")
              .sort_values(ascending=False).reset_index())
    tmpl.insert(0, "template_id", [f"T{i+1:03d}" for i in range(len(tmpl))])
    df = df.merge(tmpl[["template_id", "template"]], on="template", how="left")
    df.to_csv(PROC / "events_with_template.csv", index=False)
    tmpl.to_csv(PROC / "templates.csv", index=False)
    print(f"共歸納出 {len(tmpl)} 個事件模板")

    # ---------- 圖 1：各情境每 1,000 筆事件中的 WARNING / ERROR / CRITICAL 數 ----------
    levels = ["WARNING", "ERROR", "CRITICAL"]
    per1k = (df.groupby(["scenario", "level"]).size().unstack(fill_value=0)
               .reindex(index=SCENARIOS, columns=["INFO"] + levels, fill_value=0))
    per1k = per1k.div(per1k.sum(axis=1), axis=0) * 1000
    fig, ax = plt.subplots(figsize=(8, 4.2))
    w = 0.26
    for i, sc in enumerate(SCENARIOS):
        xs = [j + (i - 1) * (w + 0.02) for j in range(len(levels))]
        vals = per1k.loc[sc, levels]
        ax.bar(xs, vals, width=w, color=COLORS[sc], label=sc)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.3, f"{v:.1f}", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(range(len(levels)), levels)
    ax.yaxis.grid(True, color=GRID)
    style(ax, "Fig 1. Non-INFO log levels per 1,000 events", ylabel="Events per 1,000")
    ax.legend(frameon=False, ncols=3, loc="upper right")
    fig.tight_layout(); fig.savefig(FIG / "01_log_levels.png", dpi=150); plt.close(fig)

    # ---------- 圖 2：各情境的元件比例（前 8 名） ----------
    share = (df.groupby(["scenario", "component"]).size().unstack(fill_value=0)
               .reindex(SCENARIOS))
    share = share.div(share.sum(axis=1), axis=0) * 100
    top = share.mean().sort_values(ascending=False).head(8).index[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    h = 0.26
    for i, sc in enumerate(SCENARIOS):
        ys = [j + (1 - i) * (h + 0.02) for j in range(len(top))]
        ax.barh(ys, share.loc[sc, top], height=h, color=COLORS[sc], label=sc)
    ax.set_yticks(range(len(top)), [c.replace("nova.", "") for c in top], fontsize=9)
    ax.xaxis.grid(True, color=GRID)
    style(ax, "Fig 2. Share of events by component (top 8)", xlabel="% of events in scenario")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout(); fig.savefig(FIG / "02_components.png", dpi=150); plt.close(fig)

    # ---------- 圖 3：每分鐘事件數（三個情境各一格，y 軸相同） ----------
    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharey=True)
    for ax, sc in zip(axes, SCENARIOS):
        s = df[df.scenario == sc].set_index("timestamp").resample("1min").size()
        ax.plot(s.index, s.values, color=COLORS[sc], linewidth=1.2)
        ax.yaxis.grid(True, color=GRID)
        style(ax, f"{sc}  (median {s.median():.0f}/min, max {s.max():.0f}/min)")
    axes[1].set_ylabel("Events per minute", color=INK2)
    fig.suptitle("Fig 3. Events per minute over time", x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout(); fig.savefig(FIG / "03_events_per_minute.png", dpi=150); plt.close(fig)

    # ---------- 圖 4：前 20 名事件模板 ----------
    t20 = tmpl.head(20).iloc[::-1]
    labels = [f"{r.template_id}  {r.template[:60]}" for r in t20.itertuples()]
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(labels, t20["count"], color=COLORS["normal1"], height=0.7)
    ax.set_yticks(range(len(labels)), labels, fontsize=7.5)
    ax.xaxis.grid(True, color=GRID)
    style(ax, "Fig 4. Top 20 event templates (all scenarios)", xlabel="Number of events")
    fig.tight_layout(); fig.savefig(FIG / "04_top_templates.png", dpi=150); plt.close(fig)

    print("圖已存到 docs/figures/")


if __name__ == "__main__":
    main()
