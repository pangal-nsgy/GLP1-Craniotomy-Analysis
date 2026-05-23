# Data Archive

This directory holds the analytic data for the craniotomy GLP-1 Cosmos study,
shipped as a single AES-256-encrypted zip so the raw cohort cells stay behind
a passphrase but reviewers / co-authors can re-run the pipeline.

## Contents

| File | Description |
|---|---|
| `craniotomy_glp1_cosmos.zip` | AES-256 zip containing 7 CSV exports (one per outcome) |
| `MANIFEST.txt` | Plain-text listing of CSVs + row/col counts (commit-tracked) |

## Password

The archive uses the **same password as the original Epic Cosmos export**.
Co-authors with Stanford Cosmos data-access can request it from the corresponding
author. The password is **not** committed anywhere in this repository.

## Reading the archive

### Command-line (macOS / Linux)

```bash
unzip -P "$PASSWORD" data/craniotomy_glp1_cosmos.zip -d ./extracted/
```
(Built-in `unzip` on recent macOS handles WinZip-AES; if not, install
`p7zip` via Homebrew and use `7z x -p"$PASSWORD" data/craniotomy_glp1_cosmos.zip`.)

### Python

```python
import pyzipper, pandas as pd, io

with pyzipper.AESZipFile('data/craniotomy_glp1_cosmos.zip') as z:
    z.setpassword(b'YOUR_PASSWORD')
    with z.open('GLP Crani Death.csv') as f:
        df = pd.read_csv(f, header=None)
```

### GUI

7-Zip, Keka, and The Unarchiver all prompt for the password and extract normally.

## Regenerating the archive

If new outcome files arrive from the data team, drop the encrypted xlsx files
into a working directory and run:

```bash
GLP1_DATA_PATH="/path/to/GLP-1 Craniotomy" \
GLP1_DATA_PASSWORD="..." \
python3 scripts/build_data_archive.py
```

The script re-encrypts and rewrites both `craniotomy_glp1_cosmos.zip` and
`MANIFEST.txt`.

## CSV format

Each CSV is a faithful row-by-row dump of the original Cosmos Excel export
(no headers; the first 9 rows are session metadata, then a header row at
index 11, then 4 group blocks — see `src/data_loader.py` for the parser).
