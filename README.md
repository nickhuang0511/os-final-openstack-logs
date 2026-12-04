# Operating Systems Final Project — OpenStack Log Analysis

**Topic:** Investigating Operating System Behavior Through System Log Analysis (Topic 1)
**Dataset:** [Loghub OpenStack](https://github.com/logpai/loghub/tree/master/OpenStack)
**Group:** 2 · **Members:** 黃羿銘、陳翊綾、劉祐丞、吳冠柏、黃筑筠、李翊瑄、方苡家

[View the report website](https://nickhuang0511.github.io/os-final-openstack-logs/) · [Dataset](#dataset) · [Reproduce the analysis](#run-the-analysis)

## Research motivation

System logs are often the first evidence engineers check when something goes wrong, but an unusual log entry **does not automatically mean a confirmed failure**, and a real failure may not produce an unusual log entry. The OpenStack dataset includes normal runs, a failure-injected run, and labels for the faulty VMs, so we can test how well log evidence matches actual failures.

### Research questions

1. **RQ1:** Do log severity levels (ERROR/WARNING) reflect actual failures?
2. **RQ2:** How does system activity change over time, and which components and events drive the activity peaks?
3. **RQ3:** How accurately can simple per-VM rules identify the VMs with injected failures?

### Main findings

- The failure-injected run contains **0 ERROR lines**; the normal runs contain 194, mostly from a harmless race condition in a background task.
- Activity is steady at about 130 events per minute with no clear bursts; one third of all events are API polling.
- The 4 faulty VMs left no errors but took **29–51 s to spawn versus about 20 s** for normal VMs. A spawn-time rule with its threshold set from normal data only found all 4 (precision 0.80, recall 1.00; only 4 positive cases).

## Repository structure

```text
.
├── README.md                     # Overview and reproduction guide
├── requirements.txt              # Dependencies
├── data/README.md                # Where the data comes from
├── data/sample/                  # First 300 lines of each real log + labels (format demo, tests)
├── scripts/download_data.py      # Downloads and extracts the full Loghub OpenStack data into data/raw/
├── scripts/make_sample.py        # Re-creates data/sample/ from the full data
├── src/parse.py                  # Step 1: parse raw logs into 13 fields → events.csv
├── src/explore.py                # Step 2–3: event templates, Figures 1–4
├── src/detect.py                 # Step 4–5: per-VM features, rules, evaluation, Figures 5–7
├── tests/test_analysis.py        # Unit tests (no download needed)
├── notebooks/                    # Google Colab version of the same pipeline
├── docs/index.html               # GitHub Pages report website
├── docs/assets/style.css         # Website styling
├── docs/index.md                 # Plain Markdown version of the report
├── docs/figures/                 # Seven generated figures + summary.json
└── .github/workflows/check.yml   # Runs the unit tests on every push
```

## Run the analysis

Python 3.12+ from [python.org](https://www.python.org/downloads/) is recommended (tested with 3.13).

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py
python -m src.parse
python -m src.explore
python -m src.detect
python -m unittest discover -s tests -v
```

**Windows (PowerShell)**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/download_data.py
python -m src.parse
python -m src.explore
python -m src.detect
python -m unittest discover -s tests -v
```

A full run takes about one minute. The full dataset is downloaded by `download_data.py`; `data/sample/` only shows the raw format. Expected results: 207,820 lines parsed with 0 failures, 78 event templates, Rule C threshold 22.56 s, and Rule C with TP 4, FP 1, FN 0. All numbers quoted in the report are written to `docs/figures/summary.json`.

### Troubleshooting on Windows

| Problem | Fix |
|---|---|
| `.venv\Scripts\activate` is not recognized | In PowerShell, prefix it with `.\`: `.\.venv\Scripts\Activate.ps1` |
| "running scripts is disabled on this system" | Run `Set-ExecutionPolicy -Scope Process Bypass`, then activate again (applies to this window only) |
| `.venv` contains `bin\` instead of `Scripts\`, and installing matplotlib fails while building from source | Your `python` is not the python.org build (for example MSYS2 at `C:\msys64`). Install Python from python.org and create the environment with `py -3.13 -m venv .venv` |
| `python` opens the Microsoft Store | Reinstall Python and tick **Add python.exe to PATH**, or use `py` instead of `python` |
| Very slow, or files locked while creating `.venv` | Do not put the project inside a OneDrive-synced folder such as the Desktop |
| `download_data.py` fails with an SSL or network error | Download `OpenStack.tar.gz` from [Zenodo](https://zenodo.org/records/8196385) in a browser, save it as `data/OpenStack.tar.gz`, and run the script again |

### Reproducibility record

| Date | Machine | Python | Packages | Result |
|---|---|---|---|---|
| 2026-12-04 | Windows 11, team member's laptop, fresh download of this repository | 3.13.17 (python.org) | pandas 3.1.2, matplotlib 3.11.2 | All numbers identical; 9/9 tests pass |
| 2026-12-03 | Linux (Python 3.13), clean copy | 3.13 | pandas 3.0, matplotlib 3.x | All numbers identical; `summary.json` byte-for-byte identical |

## What the figures show

| Figure | Analysis | OS interpretation |
|---|---|---|
| `01_log_levels.png` | WARNING/ERROR/CRITICAL per 1,000 events | Severity records caught exceptions, not service health |
| `02_components.png` | Share of events by component | Component mix is unchanged by the failures |
| `03_events_per_minute.png` | Events per minute in each run | No bursts; background daemons form the noise floor |
| `04_top_templates.png` | Top 20 event templates | Polling dominates the log |
| `05_spawn_time.png` | Spawn time of every VM | Faulty VMs are performance failures |
| `06_rule_evaluation.png` | Precision/recall of three rules | Only timing reveals these failures |
| `07_vm_timeline.png` | Lifecycle of a faulty vs. a normal VM | The delay is in the I/O-heavy image-creation step |

## Dataset

- Source: [Loghub OpenStack](https://github.com/logpai/loghub/tree/master/OpenStack), release on [Zenodo record 8196385](https://zenodo.org/records/8196385); raw data generated on CloudLab by the DeepLog authors (Du et al., CCS 2017).
- Files: `openstack_normal1.log` (52,312 lines), `openstack_normal2.log` (137,074), `openstack_abnormal.log` (18,434), `anomaly_labels.txt` (4 faulty VM IDs).
- Raw data is downloaded by `scripts/download_data.py` and is not committed to this repository.
- Limitations: the labels give neither failure type nor time; timestamps have no time zone; only 4 faulty VMs.

## Final project checklist

- [x] At least **two testable research questions** (three: RQ1–RQ3)
- [x] At least **three analyses/comparisons** (severity, components, activity over time, event templates, per-VM rules)
- [x] At least **five informative figures or tables**, with units and captions (seven figures)
- [x] Dataset source, scope, preprocessing and fields documented
- [x] Findings connected to operating-systems concepts and limitations
- [x] Reproducible scripts, dependencies, and run instructions (re-run by a team member on Windows)
- [ ] Website report, code repository, and group presentation
- [x] Individual contributions identified

## Publishing on GitHub Pages

In **Settings → Pages**, select **Deploy from a branch**, branch `main`, folder `/docs`. After publishing, link the public page from the repository description and keep the links in this README and in `docs/index.html` pointing to the actual repository.

## Team contributions

| Member | Role |
|---|---|
| 黃羿銘 | A: project lead and integration |
| 陳翊綾 | B: Task 1, parsing and dataset profile |
| 劉祐丞 | C: Task 2, templates and activity analysis |
| 吳冠柏 | D: Task 3, detection rules and evaluation |
| 黃筑筠 | E: Task 4, OS interpretation |
| 李翊瑄 | F: repository and website |
| 方苡家 | G: reproducibility testing and slides |

## Academic integrity

AI tools assisted with coding and drafting. Every member has verified the results and can explain the code and interpretation for their part.
