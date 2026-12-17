# SchemaScout: reproducible example

This example uses the real installed package, not a browser simulation. It creates fictional inputs in a new temporary directory, checks expected outcomes, then cleans up. No download of research data is required. This is a behavior check, not a performance benchmark.

Python 3.10+ is declared in package metadata; Python 3.13 is the maintainer-tested version. From the repository root, create and activate a virtual environment (on Windows PowerShell: `py -3.13 -m venv .venv` then `.\.venv\Scripts\Activate.ps1`; on Linux: `python3.13 -m venv .venv` then `source .venv/bin/activate`). If activation is restricted, invoke the virtual environment's Python executable directly.

```sh
python -m pip install ectolink-schemascout==0.1.0rc1
python -I examples/quickstart.py
```

Expected: `status` is `PASS`. Under `evidence`, compare three changes to `sales.csv`:

- `column_reorder`: `region,amount` becomes `amount,region`. The values move with their headers.
- `column_drift`: `region,amount` becomes `region,amount,currency`.
- `column_removal`: reversing the second comparison removes `currency`.

All three `diff` commands exit 1 to signal drift. The script checks this exit code and the following result for each comparison:

```json
{"added":[],"removed":[],"changed":["sales.csv"]}
```

`added` and `removed` list **files**, not columns. The file exists in both snapshots, but its fingerprint includes column names and sampled types in header order. Even reordering alone puts it in `changed`. To tell these cases apart, compare the ordered `name` entries in each snapshot's `files["sales.csv"]["columns"]`. The diff does not verify row contents.

The script also creates a separate fictional CSV with 101 data rows. It changes the type of row 101 from an integer to text between snapshots. Both sides of each comparison use the same limit: `--sample 100` produces an unchanged diff (exit 0), while `--sample 101` reports `fictional.csv` as changed (exit 1). Run `python -I examples/quickstart.py` to reproduce both results in a fresh temporary directory. Observed types describe only sampled rows; neither outcome certifies complete data quality or the absence of changes elsewhere in a file.

## Zero rows and missing cells

Under `evidence.observed_missing`, the script reports three fictional files
with the same ordered headers: `item,quantity,remark`.

| File | `sample_rows` | `quantity.observed` / `missing` | `remark.observed` / `missing` |
| --- | ---: | --- | --- |
| `header_only.csv` | 0 | `[]` / 0 | `[]` / 0 |
| `with_rows.csv` | 2 | `["integer"]` / 1 | `[]` / 2 |
| `more_rows.csv` | 4 | `["integer"]` / 2 | `[]` / 4 |

A header-only file has no sampled cells, so `missing: 0` doesn't mean its
columns are populated. In the two-row file, one quantity is blank, and both
sampled remarks are blank. That's why the remark has no observed type in
either file even though its missing count differs.

`schema_sha256` uses the ordered column names and their observed lexical
type sets. Adding the first populated rows changes those sets relative to
the header-only file. Adding rows with the same types changes the sample
size and missing counts, not the fingerprint. Truncation is not part of
the fingerprint either. A match is not a guarantee about data values or
the whole file. The API regression is in [tests/test_core.py](../tests/test_core.py).

For contributors, install the checked-out source (`python -m pip install --no-deps .`) in a separate virtual environment, run `python -I -m unittest discover -s tests -v`, then run `python -I examples/quickstart.py --development`. The development flag explicitly permits the installed source version instead of the pinned public version. Review [SECURITY.md](../SECURITY.md) and [CONTRIBUTING.md](../CONTRIBUTING.md) before submitting reports. Use sanitized fictional examples only.
