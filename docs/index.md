# When Failures Leave No Error Message: OpenStack Log Analysis

Operating Systems Final Project · Topic 1 · Group (TBD)

[Back to repository](../README.md) · [Website version](index.html)

## 1. Introduction

OpenStack logs record how its services create, pause, and delete virtual machines (VMs). The Loghub OpenStack dataset includes normal runs, a failure-injected run, and labels for the faulty VMs, so we can test whether unusual logs correspond to actual failures.

**Research questions**

- **RQ1:** Do log severity levels (ERROR/WARNING) reflect actual failures?
- **RQ2:** How does system activity change over time, and which components and events drive the activity peaks?
- **RQ3:** How accurately can simple per-VM rules identify the VMs with injected failures?

## 2. Dataset

| Run | Lines | Time range | VMs | ERROR lines |
|---|---|---|---|---|
| normal1 | 52,312 | 2017-05-16 00:00–06:25 | 557 | 25 |
| normal2 | 137,074 | 2017-05-16 15:15 → 05-17 12:02 | 1,315 | 169 |
| abnormal | 18,434 | 2017-05-14 19:39–21:56 | 198 (4 faulty) | 0 |

Source: [Loghub OpenStack](https://github.com/logpai/loghub/tree/master/OpenStack) ([Zenodo 8196385](https://zenodo.org/records/8196385)), generated on CloudLab by the DeepLog authors. Labels name the 4 faulty VMs but not the failure type or time.

## 3. Methodology

Parse every line into 13 fields → mask variable parts into 78 event templates → summarize by level, component, and minute (rates, not totals) → aggregate per VM → test three rules → evaluate against the labels.

- **Rule A (log level):** the VM has any WARNING/ERROR/CRITICAL line.
- **Rule B (lifecycle completeness):** the VM lacks any of the 23 templates found in ≥95% of normal VMs.
- **Rule C (spawn time):** spawn time exceeds the slowest normal VM (22.56 s).

All thresholds come from the normal runs only; labels are used only for evaluation.

## 4. Results

### Figure 1 — Non-INFO levels per 1,000 events
![Levels](figures/01_log_levels.png)

WARNING rates are similar across runs; ERROR appears only in the normal runs. Severity did not mark the failures.

### Figure 2 — Share of events by component
![Components](figures/02_components.png)

The API server produces 36–41% of events in every run; the failure-injected run's mix matches normal1.

### Figure 3 — Events per minute
![Events per minute](figures/03_events_per_minute.png)

All runs hold near 130 events per minute with no bursts. normal2 drops to about 42 per minute after its last VM was created.

### Figure 4 — Top 20 event templates
![Top templates](figures/04_top_templates.png)

One third of all events are API requests listing VMs; most of the log is routine monitoring.

### Figure 5 — Spawn time per VM
![Spawn time](figures/05_spawn_time.png)

Normal VMs spawn in about 20 s; the 4 faulty VMs took 29.5–50.7 s.

### Figure 6 — Rule evaluation
![Rule evaluation](figures/06_rule_evaluation.png)

| Rule | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| A | 0 | 0 | 4 | n/a | 0.00 |
| B | 0 | 3 | 4 | 0.00 | 0.00 |
| C | 4 | 1 | 0 | 0.80 | 1.00 |

### Figure 7 — Faulty vs. normal VM timeline
![Timeline](figures/07_vm_timeline.png)

The delay is between "creating image" and "VM started" (about 13 s normally, 22–44 s for faulty VMs).

## 5. Discussion

- **Race condition and error handling:** normal-run ERRORs come from a background task reading the disk of an already-deleted VM; the task logs the exception and continues.
- **Performance failures:** the injected failures caused no exception and no error; they can only be detected by measuring time, like a watchdog.
- **Polling and daemons:** API polling and periodic background tasks dominate the log and form its noise floor.
- **Limitations:** only 4 faulty VMs; the cause of the delay is a hypothesis; failures were injected artificially; Rule B flags come from recording boundaries.

## 6. Conclusion

The injected failures were invisible to severity, component shares, and activity over time. They appeared only as slower VM creation, which a threshold learned from normal data detected (4 of 4, with 1 false alarm). With only 4 labeled failures, this is evidence about one dataset, not a general method.

## 7. References and reproducibility

- Zhu et al. (2023). Loghub. ISSRE 2023. https://github.com/logpai/loghub
- Du et al. (2017). DeepLog. ACM CCS 2017.
- Commands to reproduce: see the [README](../README.md); metrics: [summary.json](figures/summary.json)
