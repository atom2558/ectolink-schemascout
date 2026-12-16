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
    r=cli(root,'schemascout','diff','before.json','after.json',expected=1)
    require(r['changed']==['sales.csv'], 'Expected schema drift')
    return r

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--development', action='store_true', help='Run against an installed development build rather than the pinned public release')
    a = p.parse_args()
    installed = version('ectolink-schemascout')
    if not a.development:
        require(installed == '0.1.0rc1', 'Install the exact release described in QUICKSTART.md')
    with tempfile.TemporaryDirectory(prefix='ectolink_example_') as temp:
        print(json.dumps({'version': installed, 'status': 'PASS', 'evidence': schemascout(Path(temp))}, indent=2))

if __name__ == '__main__':
    main()
