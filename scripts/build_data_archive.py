"""
Convert the encrypted Cosmos craniotomy xlsx files to CSV and bundle them into a
single AES-256-encrypted zip archive that is safe to commit to a private repo.

Usage:
    GLP1_DATA_PATH="/path/to/Craniotomy GLP1 Outcomes Cosmos 4302026" \
    GLP1_DATA_PASSWORD="<request password from corresponding author>" \
    python3 scripts/build_data_archive.py

Output:
    data/craniotomy_glp1_cosmos.zip   (AES-256, password = GLP1_DATA_PASSWORD)
    data/MANIFEST.txt               (list of contained CSVs with row counts)

Notes:
    - The zip uses ZIP_DEFLATED + WZ_AES; opens with 7-Zip, Keka, the macOS
      Archive Utility's `unzip -P` fallback, and pyzipper.
    - The same password used to decrypt the source xlsx files is used here, by
      design — anyone Stanford-authorized to read the source data can read this
      archive.
    - The archive is committed to the repo via an explicit .gitignore exception.
"""

import io
import os
import sys
from pathlib import Path

import msoffcrypto
import pandas as pd
import pyzipper


REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / 'data'
OUT_ZIP = OUT_DIR / 'craniotomy_glp1_cosmos.zip'
MANIFEST = OUT_DIR / 'MANIFEST.txt'


def decrypt_to_dataframe(path: Path, password: str) -> pd.DataFrame:
    decrypted = io.BytesIO()
    with open(path, 'rb') as f:
        of = msoffcrypto.OfficeFile(f)
        of.load_key(password=password)
        of.decrypt(decrypted)
    decrypted.seek(0)
    return pd.read_excel(decrypted, engine='openpyxl', header=None)


def main():
    src_dir = os.environ.get('GLP1_DATA_PATH')
    password = os.environ.get('GLP1_DATA_PASSWORD')
    if not src_dir or not password:
        print('Set GLP1_DATA_PATH and GLP1_DATA_PASSWORD env vars.', file=sys.stderr)
        sys.exit(1)
    src = Path(src_dir)
    if not src.exists():
        print(f'Source dir not found: {src}', file=sys.stderr)
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    xlsx_files = sorted([p for p in src.glob('*.xlsx') if not p.name.startswith('~$')])
    if not xlsx_files:
        print(f'No .xlsx files found in {src}', file=sys.stderr)
        sys.exit(1)

    manifest_lines = [
        'Epic Cosmos craniotomy-cohort raw exports — converted to CSV.',
        '',
        f'Source directory: {src}',
        f'File count: {len(xlsx_files)}',
        f'Encryption: AES-256 (WinZip AES-2). Password = same as the original Cosmos export.',
        '',
        'Contents:',
    ]

    with pyzipper.AESZipFile(
        OUT_ZIP, 'w',
        compression=pyzipper.ZIP_DEFLATED,
        encryption=pyzipper.WZ_AES,
    ) as zf:
        zf.setpassword(password.encode('utf-8'))
        for xlsx in xlsx_files:
            df = decrypt_to_dataframe(xlsx, password)
            csv_buf = io.StringIO()
            df.to_csv(csv_buf, index=False, header=False)
            csv_bytes = csv_buf.getvalue().encode('utf-8')
            csv_name = xlsx.stem + '.csv'
            zf.writestr(csv_name, csv_bytes)
            manifest_lines.append(f'  - {csv_name:55s}  rows={df.shape[0]}  cols={df.shape[1]}')
            print(f'  added {csv_name}  ({len(csv_bytes):,} bytes uncompressed)')

    MANIFEST.write_text('\n'.join(manifest_lines) + '\n')
    print(f'\nWrote {OUT_ZIP}  ({OUT_ZIP.stat().st_size:,} bytes)')
    print(f'Wrote {MANIFEST}')


if __name__ == '__main__':
    main()
