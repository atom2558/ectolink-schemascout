# EctoLink SchemaScout

[Run a reproducible fictional example](examples/QUICKSTART.md) · [Report a bug](https://github.com/kristianalbertyn-svg/ectolink-schemascout/issues/new/choose)

**Release candidate 0.1.0rc1.** Python 3.10+ intended; Linux and Windows maintainer acceptance completed on Python 3.13 (one optional Windows symlink test skipped). Other platforms and versions are not qualified.

Inventory top-level CSV headers and sample-derived lexical types. Compare snapshots to find additions, removals, column order or observed type changes. No value samples are exported.

## Local usage after installing the reviewed package

```sh
python -m ectolink_schemascout scan data --output old.json
# Make a change to the dataset, then take a new snapshot.
python -m ectolink_schemascout scan data --output new.json
python -m ectolink_schemascout diff old.json new.json
```

Run `python -m ectolink_schemascout --help` for command options. Exit 2 indicates handled input or operational errors. Diff returns 1 when files are added, removed or their sampled schema signatures change; otherwise 0. Scan success returns 0. Output files are created as UTF-8 and never overwritten. Do not use PowerShell 5.1 redirection for snapshots, which may write UTF-16. A partial output from a failed disk write is not valid evidence.

## Scope and limitations

Bounds: 128 CSVs, 4,096 directory entries, 8 MiB per file, 256 columns, 100 sampled rows by default (max 1,000). No recursive scan, Excel, Parquet or actual type guarantees. Snapshot JSON is limited to 16 MiB. Schema fingerprints are not signatures and do not include missing counts, row counts or sample truncation; observed drift depends on sampling. Header-only files have zero observations. An unchanged fingerprint does not establish row-level integrity, full-file validity or identical types beyond the sample. A diff checks compatible sample limits and the shape and internal consistency of supplied snapshots, not their authenticity. Snapshots contain names; keep private if sensitive.

All input and output locations and command manifests must be trusted, locally controlled, and not concurrently changed by adversarial processes. This tool does not certify analytical accuracy or reuse rights. Outputs are local and may contain supplied labels or identifiers. Do not publish private reports.

## Development

Install the reviewed wheel, then run `python -m unittest discover -s tests -v` from the source tree. Tests use generated fictional fixtures. The tool was inspired by research inventory and schema-drift challenges; it does not claim to have processed the entire EctoLink corpus. No proprietary data or research runtime is included.

## License

Apache-2.0 for original code. See LICENSE and NOTICE.
