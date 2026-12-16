"""Local top-level CSV schema snapshots and observed sample drift."""
import argparse,csv,hashlib,io,json,re,sys
from pathlib import Path
__version__='0.1.0rc1'
SNAPSHOT_CAP=16*1024*1024

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
def read(p,cap):
    if p.is_symlink() or not p.is_file():raise ValueError('Expected regular local file')
    with p.open('rb') as f:b=f.read(cap+1)
    if len(b)>cap:raise ValueError('File exceeds limit')
    return b.decode('utf-8-sig')
def kind(v):
    if v in ('true','false'):return 'boolean'
    if re.fullmatch(r'-?(?:0|[1-9][0-9]*)',v):return 'integer'
    if re.fullmatch(r'-?(?:0|[1-9][0-9]*)\.[0-9]+',v):return 'decimal'
    return 'text'
def scan(root,sample=100,max_files=128):
    root=Path(root)
    if root.is_symlink() or not root.is_dir() or not 1<=sample<=1000 or not 1<=max_files<=128:raise ValueError('Invalid directory or limits')
    paths=[]
    for i,p in enumerate(root.iterdir()):
        if i>=4096:raise ValueError('Directory entry cap exceeded')
        if p.suffix.lower()=='.csv':
            paths.append(p)
            if len(paths)>max_files:raise ValueError('CSV file cap exceeded')
    if not paths:raise ValueError('No top-level CSV files')
    files={}
    for p in sorted(paths):
        r=csv.reader(io.StringIO(read(p,8*1024*1024),newline=''),strict=True);h=next(r,None)
        if not h or len(h)>256 or len(set(h))!=len(h) or any(not x.strip() or len(x)>256 for x in h):raise ValueError('Invalid headers')
        types=[set() for _ in h];missing=[0]*len(h);n=0;truncated=False
        for row in r:
            if n>=sample:truncated=True;break
            if len(row)!=len(h):raise ValueError('Ragged sampled CSV')
            n+=1
            for i,v in enumerate(row):
                if v=='':missing[i]+=1
                else:types[i].add(kind(v))
        columns=[{'name':x,'observed':sorted(types[i]),'missing':missing[i]} for i,x in enumerate(h)]
        signature=[(x['name'],x['observed']) for x in columns]
        files[p.name]={'sample_rows':n,'sample_truncated':truncated,'columns':columns,'schema_sha256':hashlib.sha256(canonical(signature)).hexdigest()}
    return {'format':1,'sample_limit':sample,'files':files,'scope':'Top-level CSV, sampled types only; missing counts are sample observations'}
def snapshot_files(snapshot):
    if not isinstance(snapshot,dict) or type(snapshot.get('format')) is not int or snapshot['format']!=1:
        raise ValueError('Invalid snapshot format')
    limit=snapshot.get('sample_limit')
    if type(limit) is not int or not 1<=limit<=1000:raise ValueError('Invalid sample limit')
    files=snapshot.get('files')
    if not isinstance(files,dict) or not 1<=len(files)<=128:raise ValueError('Invalid snapshot files')
    for name,entry in files.items():
        if not isinstance(name,str) or not name or len(name)>1024 or not name.lower().endswith('.csv') or not isinstance(entry,dict):raise ValueError('Invalid snapshot file entry')
        n=entry.get('sample_rows');truncated=entry.get('sample_truncated')
        if type(n) is not int or not 0<=n<=limit or type(truncated) is not bool or (truncated and n!=limit):raise ValueError('Invalid sample counts')
        columns=entry.get('columns')
        if not isinstance(columns,list) or not 1<=len(columns)<=256:raise ValueError('Invalid snapshot columns')
        names=set();signature=[]
        for col in columns:
            if not isinstance(col,dict):raise ValueError('Invalid column')
            name=col.get('name');observed=col.get('observed');missing=col.get('missing')
            if not isinstance(name,str) or not name.strip() or len(name)>256 or name in names:raise ValueError('Invalid column name')
            if not isinstance(observed,list) or any(not isinstance(v,str) or v not in ('boolean','integer','decimal','text') for v in observed) or observed!=sorted(set(observed)):raise ValueError('Invalid observed types')
            if type(missing) is not int or not 0<=missing<=n or len(observed)>n-missing or bool(observed)!=(n>missing):raise ValueError('Invalid missing count')
            names.add(name);signature.append((name,observed))
        if hashlib.sha256(canonical(signature)).hexdigest()!=entry.get('schema_sha256'):raise ValueError('Snapshot fingerprint mismatch')
    return files

def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON key')
        result[key]=value
    return result

def diff(old,new):
    a,b=snapshot_files(old),snapshot_files(new)
    if old['sample_limit']!=new['sample_limit']:raise ValueError('Incompatible snapshot settings')
    common=a.keys()&b.keys()
    return {'added':sorted(b.keys()-a.keys()),'removed':sorted(a.keys()-b.keys()),'changed':sorted(k for k in common if a[k]['schema_sha256']!=b[k]['schema_sha256'])}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',action='version',version=__version__);s=p.add_subparsers(dest='action',required=True);a=s.add_parser('scan');a.add_argument('root',type=Path);a.add_argument('--sample',type=int,default=100);a.add_argument('--output',type=Path,help='Create a new UTF-8 snapshot file; never overwrite');b=s.add_parser('diff');b.add_argument('old',type=Path);b.add_argument('new',type=Path);v=p.parse_args()
    try:
        if v.action=='scan':r=scan(v.root,v.sample);code=0
        else:r=diff(json.loads(read(v.old,SNAPSHOT_CAP),object_pairs_hook=unique_object),json.loads(read(v.new,SNAPSHOT_CAP),object_pairs_hook=unique_object));code=int(any(r.values()))
        file_output=v.action=='scan' and v.output is not None
        payload=json.dumps(r,ensure_ascii=not file_output,separators=(',',':'))+'\n'
        data=payload.encode('utf-8')
        if len(data)>SNAPSHOT_CAP:raise ValueError('Snapshot exceeds limit')
        if file_output:
            with v.output.open('xb') as f:f.write(data)
        else:print(payload,end='')
        return code
    except (ValueError,OSError,KeyError,TypeError,csv.Error,RecursionError) as e:print(f'ERROR: {e}',file=sys.stderr);return 2
