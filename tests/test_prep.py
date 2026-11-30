"""Tests for clear-frontier's bin/prep: which stage it reports for a branch already reviewed.

  python3 -m unittest tests/test_prep.py

PREP_BIN overrides the script under test (default: ../skills/clear-frontier/bin/prep).
"""
import json
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get('PREP_BIN') or os.path.join(HERE, '..', 'skills', 'clear-frontier', 'bin', 'prep')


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
        blob = self.g('hash-object', '-w', '--stdin', data=f'implemented {self.head}\nissue-file: issues/0001.md\n')
        self.g('update-ref', 'refs/frontier/stage/0001', blob)

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *args, data=None):
        return subprocess.run(['git', '-C', self.repo, *args], input=data, capture_output=True,
                              text=True, check=True).stdout.strip()

    def stage(self, review, straw):
        self.g('notes', '--ref=review', 'add', '-f', '-m', review, self.head)
        self.g('notes', '--ref=straw', 'add', '-f', '-m', straw, self.head)
        r = subprocess.run([BIN, '--repo', self.repo, '--file', '0001.md', '--id', '0001',
                            '--claim', '/usr/bin/true'], capture_output=True, text=True, timeout=60)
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
