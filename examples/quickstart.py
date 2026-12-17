"""Fictional local example; creates and cleans its own temporary directory."""
import argparse
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def cli(root, tool, *args, expected=0):
    module = tool if tool == 'dataguard' else 'ectolink_' + tool
    cmd = [sys.executable, '-I', '-m', module, *map(str, args)]
    result = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding='utf-8', timeout=90)
    require(result.returncode == expected, f'{tool}: expected exit {expected}, got {result.returncode}: {result.stdout} {result.stderr}')
    return json.loads(result.stdout) if result.stdout.strip() else None

def put(root, name, text):
    p = root / name
    p.write_bytes(text.encode('utf-8'))
    return p

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def schemascout(root):
    data = root/'data'; data.mkdir()
    put(data,'sales.csv','region,amount\nNorth,100.00\n')
    cli(root,'schemascout','scan','data','--output','before.json')
    put(data,'sales.csv','region,amount,currency\nNorth,100.00,ZAR\n')
    cli(root,'schemascout','scan','data','--output','after.json')
    put(data, 'sales.csv', 'amount,region\n100.00,North\n')
    cli(root, 'schemascout', 'scan', 'data', '--output', 'reordered.json')
    comparisons = {
        'column_reorder': ('before.json', 'reordered.json'),
        'column_drift': ('before.json', 'after.json'),
        'column_removal': ('after.json', 'before.json'),
    }
    expected = {'added': [], 'removed': [], 'changed': ['sales.csv']}
    evidence = {}
    for case, (old, new) in comparisons.items():
        result = cli(root, 'schemascout', 'diff', old, new, expected=1)
        require(result == expected, f'{case}: unexpected file diff {result}')
        evidence[case] = result

    sample_data = root/'sample_data'; sample_data.mkdir()
    csv = sample_data/'fictional.csv'
    first_hundred = 'value\n' + '1\n' * 100
    put(sample_data, 'fictional.csv', first_hundred + '2\n')
    for limit in (100, 101):
        cli(root,'schemascout','scan','sample_data','--sample',limit,'--output',f'before-{limit}.json')
    put(sample_data, 'fictional.csv', first_hundred + 'changed\n')
    for limit in (100, 101):
        cli(root,'schemascout','scan','sample_data','--sample',limit,'--output',f'after-{limit}.json')
    low=cli(root,'schemascout','diff','before-100.json','after-100.json')
    high=cli(root,'schemascout','diff','before-101.json','after-101.json',expected=1)
    require(low['changed']==[], 'Default sample should miss row 101')
    require(high['changed']==['fictional.csv'], 'Larger sample should detect row 101')
    return {**evidence, 'sample_100': low, 'sample_101': high}

def observed_missing(root):
    data = root / 'missing_data'
    data.mkdir()
    header = 'item,quantity,remark\n'
    put(data, 'header_only.csv', header)
    put(data, 'with_rows.csv', header + 'map,2,\ncompass,,\n')
    put(data, 'more_rows.csv', header + 'map,2,\ncompass,,\nmarker,3,\ncord,,\n')
    cli(root, 'schemascout', 'scan', 'missing_data', '--output', 'missing.json')
    files = json.loads((root / 'missing.json').read_text(encoding='utf-8'))['files']
    names = ('item', 'quantity', 'remark')
    expected = {
        'header_only.csv': (0, [[], [], []], [0, 0, 0]),
        'with_rows.csv': (2, [['text'], ['integer'], []], [0, 1, 2]),
        'more_rows.csv': (4, [['text'], ['integer'], []], [0, 2, 4]),
    }
    for name, (rows, observed, missing) in expected.items():
        report = files[name]
        columns = [
            {'name': column, 'observed': types, 'missing': count}
            for column, types, count in zip(names, observed, missing)
        ]
        require(report['sample_rows'] == rows and report['columns'] == columns,
                f'Unexpected observations for {name}')
    original = files['with_rows.csv']['schema_sha256']
    require(files['header_only.csv']['schema_sha256'] != original,
            'Newly observed lexical types should change the schema fingerprint')
    require(files['more_rows.csv']['schema_sha256'] == original,
            'Only the row and missing counts changed; the fingerprint should match')
    return files

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--development', action='store_true', help='Run against an installed development build rather than the pinned public release')
    a = p.parse_args()
    installed = version('ectolink-schemascout')
    if not a.development:
        require(installed == '0.1.0rc1', 'Install the exact release described in QUICKSTART.md')
    with tempfile.TemporaryDirectory(prefix='ectolink_example_') as temp:
        root = Path(temp)
        evidence = schemascout(root)
        evidence['observed_missing'] = observed_missing(root)
        print(json.dumps({'version': installed, 'status': 'PASS', 'evidence': evidence}, indent=2))

if __name__ == '__main__':
    main()
