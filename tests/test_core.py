import tempfile,unittest
from pathlib import Path
from ectolink_schemascout import scan,diff
class Tests(unittest.TestCase):
    def test_drift(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); a=p/'a.csv';b=p/'b.csv';a.write_text('id,amount\n001,2\n002,3\n');b.write_text('x\n1\n');old=scan(p);self.assertEqual(old['files']['a.csv']['columns'][0]['observed'],['text']);a.write_text('amount,id\n2,001\n3,002\n');b.unlink();(p/'c.csv').write_text('a\n3\n');new=scan(p);r=diff(old,new);self.assertEqual(r['added'],['c.csv']);self.assertEqual(r['removed'],['b.csv']);self.assertEqual(r['changed'],['a.csv']);self.assertEqual(scan(p),new)

    def test_column_changes_report_only_the_changed_file(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            path = root / 'routes.csv'
            path.write_text('origin,destination\nOak,Pine\n', encoding='utf-8')
            original = scan(root)
            # Both columns contain text, so only the header order changes.
            path.write_text('destination,origin\nPine,Oak\n', encoding='utf-8')
            reordered = scan(root)
            path.write_text('origin,destination,via\nOak,Pine,Elm\n', encoding='utf-8')
            extended = scan(root)

            expected = {'added': [], 'removed': [], 'changed': ['routes.csv']}
            self.assertEqual(diff(original, reordered), expected)
            self.assertEqual(diff(original, extended), expected)
            self.assertEqual(diff(extended, original), expected)

    def test_mixed_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'x.csv').write_text('a,b\n1,\nhello,2.3\n');r=scan(p)['files']['x.csv'];self.assertEqual(r['columns'][0]['observed'],['integer','text']);self.assertEqual(r['columns'][1]['missing'],1);self.assertEqual(r['sample_rows'],2)
    def test_header_only_and_missing_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv = root / 'observations.csv'
            header = 'item,quantity,remark\n'
            csv.write_text(header, encoding='utf-8')
            header_snapshot = scan(root)
            empty = header_snapshot['files'][csv.name]
            self.assertEqual(empty['sample_rows'], 0)
            self.assertEqual(empty['columns'], [
                {'name': name, 'observed': [], 'missing': 0}
                for name in ('item', 'quantity', 'remark')
            ])
            csv.write_text(header + 'map,2,\ncompass,,\n', encoding='utf-8')
            populated_snapshot = scan(root)
            populated = populated_snapshot['files'][csv.name]
            self.assertEqual(populated['sample_rows'], 2)
            self.assertEqual(populated['columns'], [
                {'name': 'item', 'observed': ['text'], 'missing': 0},
                {'name': 'quantity', 'observed': ['integer'], 'missing': 1},
                {'name': 'remark', 'observed': [], 'missing': 2},
            ])
            self.assertNotEqual(empty['schema_sha256'], populated['schema_sha256'])
            self.assertEqual(diff(header_snapshot, populated_snapshot)['changed'], [csv.name])
            csv.write_text(header + 'map,2,\ncompass,,\nmarker,3,\ncord,,\n', encoding='utf-8')
            grown_snapshot = scan(root)
            grown = grown_snapshot['files'][csv.name]
            self.assertEqual(grown['sample_rows'], 4)
            self.assertEqual([column['missing'] for column in grown['columns']], [0, 2, 4])
            self.assertEqual(populated['schema_sha256'], grown['schema_sha256'])
            self.assertEqual(diff(populated_snapshot, grown_snapshot)['changed'], [])
    def test_bad_schema(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/'x.csv'
            for s in ['a,a\n1,2\n','a,\n1,2\n','a,b\n1\n','']:
                a.write_text(s);self.assertRaises(ValueError,scan,p)
    def test_file_cap(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');(p/'b.csv').write_text('b\n2\n');self.assertRaises(ValueError,scan,p,max_files=1)
    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n')
            try:(p/'link.csv').symlink_to(p/'a.csv')
            except OSError:self.skipTest('symlink unavailable')
            self.assertRaises(ValueError,scan,p)
    def test_tampered_snapshot_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');old=scan(p);new=scan(p);new['files']['a.csv']['columns'][0]['name']='changed';self.assertRaises(ValueError,diff,old,new)
    def test_empty_snapshot_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');old=scan(p);old['files']={}
            self.assertRaises(ValueError,diff,old,old)
    def test_invalid_sample_counts_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');old=scan(p);new=scan(p)
            new['files']['a.csv']['columns'][0]['missing']=2
            self.assertRaises(ValueError,diff,old,new)
    def test_invalid_sample_limit_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');old=scan(p);old['sample_limit']=0
            self.assertRaises(ValueError,diff,old,old)
    def test_invalid_type_even_with_matching_fingerprint(self):
        import hashlib,json
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');old=scan(p);new=scan(p);entry=new['files']['a.csv'];entry['columns'][0]['observed']=['fictional']
            entry['schema_sha256']=hashlib.sha256(json.dumps([['a',['fictional']]],separators=(',',':')).encode()).hexdigest()
            self.assertRaises(ValueError,diff,old,new)
    def test_duplicate_json_key_refused(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_text('a\n1\n');import json
            old=p/'old.json';new=p/'new.json';s=json.dumps(scan(p));old.write_text(s);new.write_text(s.replace('"format": 1','"format": 2, "format": 1',1))
            result=subprocess.run([sys.executable,'-m','ectolink_schemascout','diff',str(old),str(new)],capture_output=True,text=True)
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
    def test_utf8_output_and_no_overwrite(self):
        import json,subprocess,sys
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'a.csv').write_bytes('city,caf\u00e9\nA,1\n'.encode('utf-8'));dest=p/'snapshot.json'
            cmd=[sys.executable,'-m','ectolink_schemascout','scan',str(p),'--output',str(dest)]
            r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            raw=dest.read_bytes();self.assertEqual(json.loads(raw.decode('utf-8'))['files']['a.csv']['columns'][1]['name'],'caf\u00e9')
            r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,2);self.assertEqual(dest.read_bytes(),raw)
