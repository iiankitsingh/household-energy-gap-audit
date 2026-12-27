"""Synthetic-only portable replay control tests; no source data needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
from shutil import which
from replay_portable import canonical_json,digest,compare_historical,metrics_identity,exit_status,exact_local_replay,output_path,require_source

class ReplayControls(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.parent=Path(self.tmp.name).resolve();self.root=self.parent/'checkout';self.root.mkdir()
        self.ref=canonical_json({'python':'3.12.16','numpy':'2.3.5','metrics':{'n':2,'mae':.1}})
    def tearDown(self):self.tmp.cleanup()
    def test_exact_or_version_only(self):
        self.assertEqual(metrics_identity(self.ref,self.ref,'3.12.16'),'exact_bytes')
        b=canonical_json({'python':'3.12.15','numpy':'2.3.5','metrics':{'n':2,'mae':.1}})
        self.assertEqual(metrics_identity(self.ref,b,'3.12.15'),'exact_except_python_version')
        with self.assertRaises(ValueError):metrics_identity(self.ref,b,'3.12.14')
    def test_other_fields_numeric_representation_rejected(self):
        for b in [canonical_json({'python':'3.12.15','numpy':'2.3.4','metrics':{'n':2,'mae':.1}}),canonical_json({'python':'3.12.15','numpy':'2.3.5','metrics':{'n':2,'mae':.10000000000001}}),canonical_json({'python':'3.12.15','numpy':'2.3.5','metrics':{'n':2.0,'mae':.1}}),b'{"python":"3.12.15","numpy":"2.3.5","metrics":{"n":2,"mae":0.1}}']:
            with self.assertRaises(ValueError):metrics_identity(self.ref,b,'3.12.15')
    def test_local_inventory_and_bytes(self):
        a=self.parent/'first';b=self.parent/'second';a.mkdir();b.mkdir()
        (a/'test.csv').write_bytes(b'x\n');(b/'test.csv').write_bytes(b'x\n');self.assertEqual(exact_local_replay(a,b,{'test.csv'}),{'test.csv':digest(a/'test.csv')})
        (b/'test.csv').write_bytes(b'y\n')
        with self.assertRaisesRegex(ValueError,'Local replay differs'):exact_local_replay(a,b,{'test.csv'})
        (b/'test.csv').write_bytes(b'x\n');(b/'extra.csv').touch()
        with self.assertRaisesRegex(ValueError,'inventory'):exact_local_replay(a,b,{'test.csv'})
    def test_historical_csv_and_strict_exit(self):
        p=self.parent/'reference.json';p.write_bytes(self.ref);a=self.parent/'first';a.mkdir();(a/'metric.csv').write_bytes(b'x\n');(a/'metrics.json').write_bytes(self.ref)
        hashes={'metric.csv':digest(a/'metric.csv'),'metrics.json':digest(p)};report=compare_historical(p,a,hashes,'3.12.16');self.assertTrue(report['all_historical_bytes_exact']);self.assertEqual(exit_status(report,True),0)
        (a/'metrics.json').write_bytes(canonical_json({'python':'3.12.15','numpy':'2.3.5','metrics':{'n':2,'mae':.1}}));report=compare_historical(p,a,hashes,'3.12.15');self.assertFalse(report['all_historical_bytes_exact']);self.assertEqual(exit_status(report,False),0);self.assertEqual(exit_status(report,True),2)
        (a/'metric.csv').write_bytes(b'changed\n')
        with self.assertRaisesRegex(ValueError,'Historical CSV differs'):compare_historical(p,a,hashes,'3.12.15')
    def test_protected_existing_and_unignored_outputs(self):
        (self.root/'results').mkdir();(self.root/'replay').mkdir()
        with self.assertRaises(ValueError):output_path(self.root,self.root/'results')
        with self.assertRaises(ValueError):output_path(self.root,self.root/'results'/'new')
        with self.assertRaises(ValueError):output_path(self.root,self.root/'replay')
        self.assertEqual(output_path(self.root,self.root/'replay'/'new'),self.root/'replay'/'new')
        self.assertEqual(output_path(self.root,self.parent/'external'),self.parent/'external')
        (self.root/'replay'/'link').symlink_to(self.root/'results',target_is_directory=True)
        with self.assertRaises(ValueError):output_path(self.root,self.root/'replay'/'link'/'new')
    @unittest.skipUnless(which('git'),'Git required for checkout guard test')
    def test_tracked_output_path_and_ignore_policy(self):
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        with self.assertRaisesRegex(ValueError,'Git-ignored'):output_path(self.root,self.root/'replay'/'new')
        (self.root/'.gitignore').write_text('replay/\n')
        self.assertEqual(output_path(self.root,self.root/'replay'/'new'),self.root/'replay'/'new')
        existing=self.root/'replay'/'old';existing.mkdir(parents=True);p=existing/'tracked.csv';p.write_text('synthetic\n')
        subprocess.run(['git','add','-f','replay/old/tracked.csv'],cwd=self.root,check=True)
        p.unlink();existing.rmdir()
        with self.assertRaisesRegex(ValueError,'tracked paths'):output_path(self.root,existing)
    def test_invalid_source_rejected(self):
        p=self.parent/'source.zip';p.write_bytes(b'other data')
        with self.assertRaisesRegex(ValueError,'exact original source ZIP'):require_source(p)

if __name__=='__main__':unittest.main()
