"""Tests for clear-frontier's bin/prep: which stage it reports for a branch already reviewed.

  python3 -m unittest tests/test_prep.py

PREP_BIN overrides the script under test (default: ../skills/clear-frontier/bin/prep), and
FRONTIER_RECORD the frontier-record it reads the run's records with (default: ../bin/frontier-record).
"""
import json
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get('PREP_BIN') or os.path.join(HERE, '..', 'skills', 'clear-frontier', 'bin', 'prep')
RECORD = os.environ.get('FRONTIER_RECORD') or os.path.join(HERE, '..', 'bin', 'frontier-record')


class Prep(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, 'repo')
        os.makedirs(os.path.join(self.repo, 'issues'))
        self.g('init', '-q', '-b', 'main')
        for k, v in (('user.name', 't'), ('user.email', 't@t'), ('commit.gpgsign', 'false')):
            self.g('config', k, v)
        with open(os.path.join(self.repo, 'issues', '0001.md'), 'w') as fh:
            fh.write('---\ntitle: one\nstate: open\ngate: true\n---\n')
        self.g('add', '.')
        self.g('commit', '-qm', 'start')
        self.g('branch', 'frontier/0001')
        self.head = self.g('rev-parse', 'frontier/0001')
        # The run's records live in a scratch hq, which registers the repo as run t.
        hq = os.path.join(self.tmp.name, 'hq')
        os.makedirs(hq)
        with open(os.path.join(hq, 'runs.tsv'), 'w') as fh:
            fh.write(f't\t{self.repo}\n')
        self.env = dict(os.environ, FRONTIER_HQ=hq, FRONTIER_RECORD=RECORD)
        self.record('stage', data=f'implemented {self.head}\nissue-file: issues/0001.md\n')

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *args, data=None):
        return subprocess.run(['git', '-C', self.repo, *args], input=data, capture_output=True,
                              text=True, check=True).stdout.strip()

    def record(self, kind, *head, data):
        subprocess.run([RECORD, '--repo', self.repo, 'write', kind, '0001', *head], input=data, text=True,
                       env=self.env, check=True)

    def stage(self, review, straw):
        self.record('review', self.head, data=review + '\n')
        self.record('straw', self.head, data=straw + '\n')
        r = subprocess.run([BIN, '--repo', self.repo, '--file', '0001.md', '--id', '0001',
                            '--claim', '/usr/bin/true'], capture_output=True, text=True, timeout=60, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])['stage']

    def test_an_approved_and_cleared_head_is_reviewed(self):
        self.assertEqual(self.stage('approve 0001: ok', 'clear 0001: ok'), 'reviewed')

    def test_a_hold_written_as_a_list_item_holds_it(self):
        for line in ('- HOLD: D7 x', '* DECISION: which format', '  HOLD: D8 y'):
            self.assertEqual(self.stage(f'approve 0001: ok\n{line}', 'clear 0001: ok'), 'implemented', line)

    def test_a_straw_note_for_another_id_doesnt_clear_it(self):
        self.assertEqual(self.stage('approve 0001: ok', 'clear 00012: ok'), 'implemented')

    def test_a_fix_rounds_straw_note_doesnt_clear_it(self):
        self.assertEqual(self.stage('approve 0001: ok', 'delta-clear 0001: ok'), 'implemented')


if __name__ == '__main__':
    unittest.main()
