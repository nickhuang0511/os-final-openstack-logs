"""
步驟 4：以 VM 為單位整理事件序列，計算每台 VM 的特徵
步驟 5：三種異常規則 + 和 anomaly_labels.txt 比對（precision / recall）

讀 data/processed/events_with_template.csv，輸出：
    data/processed/vm_features.csv   每台 VM 一行的特徵表
    data/processed/rule_results.csv  每種規則的混淆矩陣與 precision / recall
    docs/figures/05_spawn_time.png ~ 07_vm_timeline.png

執行方式（在專案根目錄）：
    python -m src.detect

重要原則：規則的門檻「只用正常情境（normal1、normal2）的資料」決定，
再套用到故障情境（abnormal）。標籤只用在最後評估，不用來調門檻，
否則等於偷看答案。
"""

from pathlib import Path

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "docs" / "figures"

SCENARIOS = ["normal1", "normal2", "abnormal"]
COLORS = {"normal1": "#2a78d6", "normal2": "#1baf7a", "abnormal": "#eb6834"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"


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


# ================= 步驟 4：每台 VM 的特徵 =================
def build_vm_features(df: pd.DataFrame) -> pd.DataFrame:
    """把「一行一事件」的表，整理成「一台 VM 一行」的特徵表。"""
    vm = df[df["instance_id"].notna()].copy()

    # 從訊息中取出 nova 自己記錄的耗時（秒）
    def took(action):
        return vm["message"].str.extract(rf"Took ([\d.]+) seconds to {action}")[0].astype(float)

    vm["spawn_sec"] = took("spawn")          # 在 hypervisor 上建立 VM 花的時間
    vm["build_sec"] = took("build")          # 整個建立流程花的時間
    vm["destroy_sec"] = took("destroy")      # 銷毀 VM 花的時間
    vm["dealloc_sec"] = took("deallocate")   # 釋放網路資源花的時間

    keys = ["scenario", "instance_id"]
    g = vm.groupby(keys)
    feat = g[["spawn_sec", "build_sec", "destroy_sec", "dealloc_sec"]].max()
    feat["n_events"] = g.size()                                  # 這台 VM 有幾筆事件
    feat["n_templates"] = g["template_id"].nunique()             # 出現過幾種事件
    feat["n_warn_error"] = g["level"].agg(lambda s: s.isin(["WARNING", "ERROR", "CRITICAL"]).sum())
    feat["first_seen"] = g["timestamp"].min()
    feat["last_seen"] = g["timestamp"].max()
    feat["lifetime_sec"] = (feat["last_seen"] - feat["first_seen"]).dt.total_seconds()
    feat["template_set"] = g["template_id"].agg(lambda s: ",".join(sorted(set(s))))
    feat["is_anomalous_vm"] = g["is_anomalous_vm"].max()
    return feat.reset_index()


# ================= 步驟 5：三種規則 =================
def standard_templates(normal: pd.DataFrame, min_share: float = 0.95) -> set[str]:
    """正常 VM 的「標準流程」：在 95% 以上正常 VM 都出現過的事件模板。"""
    sets = normal["template_set"].str.split(",")
    counts = sets.explode().value_counts()
    return set(counts[counts >= min_share * len(normal)].index)


def apply_rules(feat: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    normal = feat[feat["scenario"] != "abnormal"]

    # 規則 A：日誌等級 —— 這台 VM 有任何 WARNING / ERROR / CRITICAL
    feat["rule_A_level"] = feat["n_warn_error"] > 0

    # 規則 B：流程完整性 —— 缺少「標準流程」中的任何一步
    std = standard_templates(normal)
    feat["rule_B_sequence"] = feat["template_set"].str.split(",").map(lambda s: not std.issubset(s))

    # 規則 C：建立耗時 —— spawn 時間超過「所有正常 VM 中最慢的那台」
    spawn_threshold = normal["spawn_sec"].max()
    feat["rule_C_spawn"] = feat["spawn_sec"] > spawn_threshold

    params = {"standard_templates": sorted(std), "spawn_threshold": spawn_threshold}
    return feat, params


def evaluate(feat: pd.DataFrame, rules: list[str]) -> pd.DataFrame:
    """在故障情境中和標籤比對；另外統計規則在正常情境的誤報數。"""
    ab = feat[feat["scenario"] == "abnormal"]
    normal = feat[feat["scenario"] != "abnormal"]
    y = ab["is_anomalous_vm"]
    rows = []
    for r in rules:
        p = ab[r]
        tp = int((p & y).sum()); fp = int((p & ~y).sum())
        fn = int((~p & y).sum()); tn = int((~p & ~y).sum())
        rows.append({
            "rule": r, "TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "precision": tp / (tp + fp) if tp + fp else float("nan"),
            "recall": tp / (tp + fn) if tp + fn else float("nan"),
            "flagged_in_normal": int(normal[r].sum()),
            "normal_vms": len(normal),
        })
    return pd.DataFrame(rows)


# ================= 圖 5～7 =================
def fig5_spawn(feat, threshold):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    rng = pd.Series(range(len(feat))).sample(frac=1, random_state=0).values  # 固定的上下抖動，避免點重疊
    ys = {}
    for i, sc in enumerate(SCENARIOS):
        d = feat[(feat["scenario"] == sc) & feat["spawn_sec"].notna()]
        jitter = (rng[: len(d)] % 100) / 100 * 0.5 - 0.25
        y = pd.Series([2 - i + j for j in jitter], index=d.index)
        ys.update(y.to_dict())
        ax.scatter(d["spawn_sec"], y, s=10, color=COLORS[sc], alpha=0.55, linewidths=0)
    lab = feat[feat["is_anomalous_vm"]]
    ax.scatter(lab["spawn_sec"], [ys[i] for i in lab.index], s=80, facecolors="none",
               edgecolors=INK, linewidths=1.2, label="labeled faulty VM")
    ax.axvline(threshold, color=INK2, linestyle="--", linewidth=1)
    ax.text(threshold + 0.4, 2.45, f"threshold = slowest normal VM ({threshold:.1f} s)",
            color=INK2, fontsize=8.5, va="center")
    ax.set_yticks([2, 1, 0], SCENARIOS)
    ax.set_ylim(-0.6, 2.7)
    ax.xaxis.grid(True, color=GRID)
    style(ax, "Fig 5. Time to spawn each VM on the hypervisor", xlabel="Seconds")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout(); fig.savefig(FIG / "05_spawn_time.png", dpi=150); plt.close(fig)


def fig6_rules(res):
    names = {"rule_A_level": "A: log level", "rule_B_sequence": "B: missing step",
             "rule_C_spawn": "C: slow spawn"}
    fig, ax = plt.subplots(figsize=(8, 4))
    x = range(len(res)); w = 0.36
    pr = res["precision"].fillna(0); rc = res["recall"]
    ax.bar([i - w / 2 - 0.01 for i in x], pr, width=w, color="#2a78d6", label="precision")
    ax.bar([i + w / 2 + 0.01 for i in x], rc, width=w, color="#eb6834", label="recall")
    for i, r in res.reset_index(drop=True).iterrows():
        p_txt = "n/a" if pd.isna(r["precision"]) else f"{r['precision']:.2f}"
        ax.text(i - w / 2 - 0.01, (0 if pd.isna(r["precision"]) else r["precision"]) + 0.02,
                p_txt, ha="center", fontsize=8.5, color=INK2)
        ax.text(i + w / 2 + 0.01, r["recall"] + 0.02, f"{r['recall']:.2f}",
                ha="center", fontsize=8.5, color=INK2)
        ax.text(i, -0.17, f"TP {r.TP}  FP {r.FP}  FN {r.FN}", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(list(x), [names[r] for r in res["rule"]])
    ax.set_ylim(0, 1.15)
    ax.yaxis.grid(True, color=GRID)
    style(ax, "Fig 6. Detection rules vs. ground-truth labels (abnormal run, 198 VMs)")
    ax.legend(frameon=False, ncols=2, loc="upper left")
    fig.tight_layout(); fig.savefig(FIG / "06_rule_evaluation.png", dpi=150); plt.close(fig)


def fig7_timeline(df, feat):
    """一台故障 VM 和一台典型正常 VM 的事件時間軸。"""
    ab = feat[feat["scenario"] == "abnormal"]
    faulty = ab[ab["is_anomalous_vm"]].sort_values("spawn_sec").iloc[-1]["instance_id"]
    normal = feat[feat["scenario"] == "normal1"]
    typical = normal.iloc[(normal["spawn_sec"] - normal["spawn_sec"].median()).abs().argsort().iloc[0]]["instance_id"]
    steps = {"T029": "claim", "T014": "creating image", "T018": "VM started",
             "T019": "paused", "T007": "resumed", "T016": "build done",
             "T035": "terminating", "T013": "VM stopped"}
    fig, ax = plt.subplots(figsize=(10, 3.6))
    for row, (vm_id, sc, label) in enumerate([(faulty, "abnormal", "faulty VM"),
                                               (typical, "normal1", "typical normal VM")]):
        e = df[(df["instance_id"] == vm_id) & df["template_id"].isin(steps)]
        e = e.drop_duplicates("template_id")
        t0 = e["timestamp"].min()
        xs = (e["timestamp"] - t0).dt.total_seconds()
        y = 1 - row
        ax.plot([0, xs.max()], [y, y], color=GRID, linewidth=2, zorder=1)
        ax.scatter(xs, [y] * len(xs), s=36, color=COLORS[sc], zorder=2)
        for k, (x, t) in enumerate(zip(xs, e["template_id"])):
            ax.text(x, y + (0.13 if k % 2 == 0 else -0.2), steps[t], fontsize=7.5,
                    color=INK2, ha="center")
        ax.text(-1.5, y, f"{label}\n{vm_id[:8]}", ha="right", va="center", fontsize=8.5, color=INK)
    ax.set_yticks([]); ax.set_ylim(-0.5, 1.5)
    ax.xaxis.grid(True, color=GRID)
    style(ax, "Fig 7. Lifecycle events of a faulty VM vs. a typical normal VM",
          xlabel="Seconds since resource claim")
    ax.spines["left"].set_visible(False)
    fig.tight_layout(); fig.savefig(FIG / "07_vm_timeline.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def write_summary(df, feat, params, res) -> None:
    """把報告中引用的關鍵數字存成 docs/figures/summary.json，網站與 README 的數字都以此為準。"""
    by_sc = df.groupby("scenario")
    summary = {
        "log_lines": int(len(df)),
        "lines_by_scenario": by_sc.size().to_dict(),
        "error_lines_by_scenario": df[df["level"] == "ERROR"].groupby("scenario").size()
                                     .reindex(SCENARIOS, fill_value=0).to_dict(),
        "event_templates": int(df["template_id"].nunique()),
        "vms_by_scenario": feat.groupby("scenario").size().to_dict(),
        "labeled_faulty_vms": int(feat["is_anomalous_vm"].sum()),
        "median_spawn_sec_by_scenario": feat.groupby("scenario")["spawn_sec"].median().round(2).to_dict(),
        "faulty_vm_spawn_sec": sorted(feat.loc[feat["is_anomalous_vm"], "spawn_sec"].round(2).tolist()),
        "spawn_threshold_sec": round(float(params["spawn_threshold"]), 2),
        "standard_lifecycle_templates": len(params["standard_templates"]),
        "rules": json.loads(res.to_json(orient="records")),
    }
    (FIG / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))


def main() -> None:
    FIG.mkdir(exist_ok=True)
    df = pd.read_csv(PROC / "events_with_template.csv", parse_dates=["timestamp"], low_memory=False)

    feat = build_vm_features(df)
    feat, params = apply_rules(feat)
    feat.to_csv(PROC / "vm_features.csv", index=False)
    print(f"VM 數：{feat.groupby('scenario').size().to_dict()}")
    print(f"標準流程：{len(params['standard_templates'])} 個事件模板")
    print(f"規則 C 門檻：{params['spawn_threshold']:.2f} 秒")

    rules = ["rule_A_level", "rule_B_sequence", "rule_C_spawn"]
    res = evaluate(feat, rules)
    res.to_csv(PROC / "rule_results.csv", index=False)
    print(res.to_string(index=False))

    write_summary(df, feat, params, res)
    fig5_spawn(feat, params["spawn_threshold"])
    fig6_rules(res)
    fig7_timeline(df, feat)
    print("圖已存到 docs/figures/")


if __name__ == "__main__":
    main()
