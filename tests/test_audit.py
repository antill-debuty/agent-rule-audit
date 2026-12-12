import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'audit.py'
class AuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def write(self,name,body):
        p=self.root/name;p.write_bytes(body.encode('utf-8'));return str(p)
    def run_cli(self,*args):
        return subprocess.run([sys.executable,str(SCRIPT),*args],capture_output=True,text=True)
    def test_measure_japanese_and_duplicate(self):
        p=self.write('rules','安全\n安全\n')
        r=self.run_cli('inspect',p,'--runs-per-day','8');self.assertEqual(r.returncode,0)
        d=json.loads(r.stdout)['files'][0];self.assertEqual(d['bytes'],14);self.assertEqual(d['characters'],6);self.assertEqual(d['duplicate_nonempty_lines'],1);self.assertEqual(d['estimated_full_read_bytes_per_day'],112)
    def test_preserved(self):
        b=self.write('before','Do not post.\nDuplicate text.\nDuplicate text.\n');a=self.write('after','Do not post.\n');l=self.write('locks','Do not post.\n')
        r=self.run_cli('compare',b,a,'--locks',l);self.assertEqual(r.returncode,0);self.assertTrue(json.loads(r.stdout)['exact_lock_check_pass'])
    def test_missing(self):
        b=self.write('before','Do not post.');a=self.write('after','Post now.');l=self.write('locks','Do not post.')
        r=self.run_cli('compare',b,a,'--locks',l);self.assertEqual(r.returncode,1);self.assertEqual(json.loads(r.stdout)['missing_lock_numbers_after'],[1])
    def test_empty_locks(self):
        b=self.write('before','x');a=self.write('after','x');l=self.write('locks','\n')
        self.assertEqual(self.run_cli('compare',b,a,'--locks',l).returncode,2)
    def test_read_only(self):
        p=self.write('input','Do not post.\n');before=Path(p).read_bytes();self.assertEqual(self.run_cli('inspect',p).returncode,0);self.assertEqual(Path(p).read_bytes(),before)
    def test_no_content_in_report(self):
        p=self.write('private','SECRET_EXAMPLE_NOT_REAL');r=self.run_cli('inspect',p);self.assertNotIn('SECRET_EXAMPLE_NOT_REAL',r.stdout);self.assertNotIn(p,r.stdout)
    def test_invalid_utf8(self):
        p=self.root/'invalid';p.write_bytes(b'\xff');self.assertEqual(self.run_cli('inspect',str(p)).returncode,2)
    def test_negative_frequency(self):
        p=self.write('input','x');self.assertEqual(self.run_cli('inspect',p,'--runs-per-day','-1').returncode,2)
if __name__=='__main__':unittest.main()
