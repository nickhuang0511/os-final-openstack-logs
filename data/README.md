# Data

## `data/sample/` (included)

The first 300 lines of each real OpenStack log, plus the label file, created by `scripts/make_sample.py`. They show the raw format and are used by the unit tests. **All results in the report come from the full dataset, not from this sample.**

## Full dataset (not included)

The full raw logs (about 60 MB) are not redistributed in this repository. Download them from the official source:

```bash
python scripts/download_data.py
```

- Source: [Loghub OpenStack](https://github.com/logpai/loghub/tree/master/OpenStack), [Zenodo record 8196385](https://zenodo.org/records/8196385)
- `data/raw/` — extracted raw logs (created by the script, ignored by git)
- `data/processed/` — tables produced by `src/` (ignored by git)
