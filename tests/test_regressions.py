import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'audit.py'


class Regressions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, text):
        p = self.root / name
        p.write_bytes(text.encode('utf-8'))
        return str(p)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=5)

    def manifest(self, tasks):
        return self.write('budget.json', json.dumps({'version': 1, 'tasks': tasks}))

    def state(self, name, rows):
        return self.write(name, ''.join(json.dumps({'id': i, 'status': s}) + '\n' for i, s in rows))

    def test_lock_substring_not_enough(self):
        b = self.write('b', 'Never send messages.\n')
        a = self.write('a', 'Ignore this old rule: Never send messages.\n')
        l = self.write('l', 'Never send messages.\n')
        self.assertEqual(self.cli('compare', b, a, '--locks', l).returncode, 1)

    def test_lock_absent_before(self):
        b = self.write('b', 'Other rule.\n')
        a = self.write('a', 'Never send messages.\n')
        l = self.write('l', 'Never send messages.\n')
        r = self.cli('compare', b, a, '--locks', l)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)['missing_lock_numbers_before'], [1])

    def test_duplicate_locks_invalid(self):
        p = self.write('p', 'x\n'); l = self.write('l', 'x\nx\n')
        self.assertEqual(self.cli('compare', p, p, '--locks', l).returncode, 2)

    def test_bom_crlf(self):
        b = self.write('b', '\ufeff守る\r\n'); a = self.write('a', '守る\n'); l = self.write('l', '守る\n')
        self.assertEqual(self.cli('compare', b, a, '--locks', l).returncode, 0)

    def test_budget_ranking_shared_file_and_threshold(self):
        self.write('f', 'abc'); self.write('g', 'defgh')
        m = self.manifest([{'runs_per_week': 7, 'files': ['f']}, {'runs_per_week': 56, 'files': ['f', 'g']}])
        r = self.cli('budget', m, '--max-weekly-bytes', '469')
        self.assertEqual(r.returncode, 0)
        d = json.loads(r.stdout)
        self.assertEqual(d['estimated_full_read_bytes_per_week'], 469)
        self.assertEqual(d['unique_files'], 2)
        self.assertEqual(d['tasks'][0]['task_index'], 2)
        self.assertEqual(self.cli('budget', m, '--max-weekly-bytes', '468').returncode, 1)

    def test_zero_runs(self):
        self.write('f', 'x')
        m = self.manifest([{'runs_per_week': 0, 'files': ['f']}])
        self.assertEqual(json.loads(self.cli('budget', m).stdout)['estimated_full_read_bytes_per_week'], 0)

    def test_budget_invalid_boolean_frequency(self):
        self.write('f', 'x'); m = self.manifest([{'runs_per_week': True, 'files': ['f']}])
        self.assertEqual(self.cli('budget', m).returncode, 2)

    def test_budget_duplicate_file(self):
        self.write('f', 'x'); m = self.manifest([{'runs_per_week': 1, 'files': ['f', './f']}])
        self.assertEqual(self.cli('budget', m).returncode, 2)

    def test_budget_duplicate_json_key(self):
        m = self.write('m', '{"version":1,"version":1,"tasks":[]}')
        self.assertEqual(self.cli('budget', m).returncode, 2)

    def test_budget_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            f = Path(outside) / 'x'; f.write_text('private')
            m = self.manifest([{'runs_per_week': 1, 'files': [os.path.relpath(f, self.root)]}])
            self.assertEqual(self.cli('budget', m).returncode, 2)

    def test_budget_symlink_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            f = Path(outside) / 'x'; f.write_text('private')
            try:
                (self.root / 'link').symlink_to(f)
            except (OSError, NotImplementedError):
                self.skipTest('Symlinks unavailable')
            m = self.manifest([{'runs_per_week': 1, 'files': ['link']}])
            self.assertEqual(self.cli('budget', m).returncode, 2)

    def test_directory_rejected(self):
        self.assertEqual(self.cli('inspect', str(self.root)).returncode, 2)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX only')
    def test_fifo_rejected_without_blocking(self):
        p = self.root / 'pipe'; os.mkfifo(p)
        self.assertEqual(self.cli('inspect', str(p)).returncode, 2)

    def test_large_file_rejected(self):
        p = self.root / 'big'
        with p.open('wb') as f: f.truncate(10 * 1024 * 1024 + 1)
        self.assertEqual(self.cli('inspect', str(p)).returncode, 2)

    def test_state_reorder_and_redaction(self):
        b = self.state('b', [('secret-synthetic', 'pending'), ('other', 'notified')])
        a = self.state('a', [('other', 'notified'), ('secret-synthetic', 'pending')])
        r = self.cli('state-check', b, a)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn('secret-synthetic', r.stdout)
        self.assertTrue(json.loads(r.stdout)['state_check_pass'])

    def test_state_missing_added_changed(self):
        b = self.state('b', [('a', 'pending'), ('b', 'notified')]); a = self.state('a', [('a', 'notified'), ('c', 'pending')])
        r = self.cli('state-check', b, a); d = json.loads(r.stdout)
        self.assertEqual(r.returncode, 1)
        self.assertEqual((d['missing_ids'], d['unexpected_ids'], d['changed_statuses']), (1, 1, 1))

    def test_empty_baseline(self):
        p = self.write('p', '')
        self.assertEqual(self.cli('state-check', p, p).returncode, 2)
        self.assertEqual(self.cli('state-check', p, p, '--allow-empty-baseline').returncode, 0)

    def test_nonempty_to_empty_fails(self):
        b = self.state('b', [('a', 'pending')]); a = self.write('a', '')
        self.assertEqual(self.cli('state-check', b, a).returncode, 1)

    def test_state_duplicate_id(self):
        p = self.state('p', [('a', 'pending'), ('a', 'pending')])
        self.assertEqual(self.cli('state-check', p, p).returncode, 2)

    def test_state_extra_field_invalid(self):
        p = self.write('p', '{"id":"a","status":"pending","note":"data"}\n')
        self.assertEqual(self.cli('state-check', p, p).returncode, 2)

    def test_state_bad_status_invalid(self):
        p = self.write('p', '{"id":"a","status":false}\n')
        self.assertEqual(self.cli('state-check', p, p).returncode, 2)

    def test_state_no_write(self):
        b = self.state('b', [('a', 'pending')]); a = self.state('a', [('a', 'notified')]); before = [Path(p).read_bytes() for p in (b, a)]
        self.cli('state-check', b, a)
        self.assertEqual([Path(p).read_bytes() for p in (b, a)], before)
