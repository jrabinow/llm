"""Tests for clear-frontier's merge-lane.sh: what a queue pass takes while a run is still writing
branches, --follow, and --ratify. Each runs against a scratch repo.

  python3 -m unittest tests/test_merge_lane.py

MERGE_LANE_BIN overrides the script under test (default: ../skills/clear-frontier/merge-lane.sh), and
FRONTIER_RECORD the frontier-record it reads the run's records with (default: ../bin/frontier-record).
"""
import os
import socket
import subprocess
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get('MERGE_LANE_BIN') or os.path.join(HERE, '..', 'skills', 'clear-frontier', 'merge-lane.sh')
RECORD = os.environ.get('FRONTIER_RECORD') or os.path.join(HERE, '..', 'bin', 'frontier-record')

CLOSE = """#!/usr/bin/env bash
f=issues/$1.md
sed 's/^state: open$/state: closed/' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
"""


class MergeLane(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, 'repo')
        os.makedirs(os.path.join(self.repo, 'issues'))
        os.makedirs(os.path.join(self.repo, 'bin'))
        self.g('init', '-q', '-b', 'main')
        for k, v in (('user.name', 't'), ('user.email', 't@t'), ('commit.gpgsign', 'false')):
            self.g('config', k, v)
        with open(os.path.join(self.repo, 'bin', 'close'), 'w') as fh:
            fh.write(CLOSE)
        os.chmod(os.path.join(self.repo, 'bin', 'close'), 0o755)
        with open(os.path.join(self.repo, '.gitignore'), 'w') as fh:
            fh.write('.claude/\n')
        for i in ('0001', '0002'):
            with open(os.path.join(self.repo, 'issues', f'{i}.md'), 'w') as fh:
                fh.write(f'---\ntitle: issue {i}\nstate: open\ngate: true\n---\n')
        self.g('add', '.')
        self.g('commit', '-qm', 'start')
        self.cfg = os.path.join(self.tmp.name, 'queue.env')
        with open(self.cfg, 'w') as fh:
            fh.write(f"REPO={self.repo}\nFULL_TESTS=true\nCLOSE_CMD=bin/close\nRELEASE_CMD=true\n")
        # The run's records live in a scratch hq, which registers the repo as run t.
        self.hq = os.path.join(self.tmp.name, 'hq')
        os.makedirs(self.hq)
        with open(os.path.join(self.hq, 'runs.tsv'), 'w') as fh:
            fh.write(f't\t{self.repo}\n')
        for a in (('init', '-q', '-b', 'main'), ('config', 'user.name', 't'), ('config', 'user.email', 't@t'),
                  ('config', 'commit.gpgsign', 'false')):
            subprocess.run(['git', '-C', self.hq, *a], check=True)
        self.env = dict(os.environ, QUEUE_CONFIG=self.cfg, FOLLOW_POLL='1', FRONTIER_HQ=self.hq,
                        FRONTIER_RECORD=RECORD)

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *args, data=None):
        return subprocess.run(['git', '-C', self.repo, *args], input=data, capture_output=True,
                              text=True, check=True).stdout.strip()

    def commit_on(self, id, name):
        """A commit on frontier/<id> touching <name>, as an implementer or a fix would make it."""
        base = f'frontier/{id}' if self.has(f'refs/heads/frontier/{id}') else 'main'
        tree = os.path.join(self.tmp.name, f'wt-{id}')
        if not os.path.exists(tree):
            self.g('worktree', 'add', '-q', '-b', f'frontier/{id}', tree, base)
        with open(os.path.join(tree, name), 'w') as fh:
            fh.write(name + '\n')
        subprocess.run(['git', '-C', tree, 'add', name], check=True)
        subprocess.run(['git', '-C', tree, 'commit', '-qm', name], check=True)
        head = self.g('rev-parse', f'frontier/{id}')
        self.record('write', 'stage', id, data=f'implemented {head}\nissue-file: issues/{id}.md\n')
        return head

    def record(self, *args, data=None):
        """frontier-record run on the scratch repo: (exit code, output)."""
        p = subprocess.run([RECORD, '--repo', self.repo, *args], input=data, capture_output=True, text=True,
                           env=self.env)
        return p.returncode, p.stdout

    def has(self, ref):
        return subprocess.run(['git', '-C', self.repo, 'rev-parse', '-q', '--verify', ref],
                              capture_output=True).returncode == 0

    def review(self, head, id, text='approve {id}: ok'):
        self.record('write', 'review', id, head, data=text.format(id=id) + '\n')

    def straw(self, head, id, word='clear'):
        self.record('write', 'straw', id, head, data=f'{word} {id}: ok\n')

    def ratified(self, id):
        return self.record('show', 'ratified', id)[0] == 0

    def queue(self, *args):
        return subprocess.run(['bash', BIN, '--queue', *args], capture_output=True, text=True,
                              env=self.env, timeout=120)

    def closed(self, id):
        return 'state: closed' in self.g('show', f'main:issues/{id}.md')

    def hold_lock(self):
        """The queue's lock, held by a live process on this host, as a pass in progress holds it."""
        blob = self.g('hash-object', '-w', '--stdin',
                      data=f'pid={os.getpid()} host={socket.gethostname()} at={int(time.time())}\n')
        self.g('update-ref', 'refs/locks/merge-queue', blob)

    # A pass while a run is still writing branches

    def test_an_approved_and_cleared_head_lands(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        r = self.queue()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.closed('0001'))

    def test_a_commit_after_approval_waits_for_its_own_review(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        self.commit_on('0001', 'b')   # a fix the run is still writing
        r = self.queue()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn('nothing approved waits', r.stdout)
        self.assertFalse(self.closed('0001'))

    def test_a_fix_rounds_straw_man_doesnt_clear_a_head(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001', 'delta-clear')   # the final whole-branch straw-man is still running
        self.assertIn('nothing approved waits', self.queue().stdout)
        self.straw(h, '0001')                   # it clears the branch
        self.assertEqual(self.queue().returncode, 0)
        self.assertTrue(self.closed('0001'))

    def test_a_straw_note_for_another_id_doesnt_clear_a_head(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '00012')   # an id that merely starts with 0001
        self.assertIn('nothing approved waits', self.queue().stdout)
        self.assertFalse(self.closed('0001'))

    def test_a_pass_while_another_holds_the_lock_takes_nothing(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        self.hold_lock()
        r = self.queue()
        self.assertEqual(r.returncode, 22, r.stdout)
        self.assertFalse(self.closed('0001'))

    # --follow

    def test_follow_lands_a_head_as_it_clears_and_exits_on_the_runs_result(self):
        out = os.path.join(self.tmp.name, 'run.output')
        p = subprocess.Popen(['bash', BIN, '--queue', '--follow', out], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, env=self.env)
        try:
            h1 = self.commit_on('0001', 'a')
            self.review(h1, '0001')
            h2 = self.commit_on('0002', 'b')
            self.review(h2, '0002')
            self.straw(h2, '0002', 'delta-clear')   # 0002's run is still reviewing it
            self.straw(h1, '0001')                   # 0001 clears mid-run
            deadline = time.time() + 30
            while not self.closed('0001') and time.time() < deadline:
                time.sleep(0.5)
            self.assertTrue(self.closed('0001'), 'follow did not land 0001 mid-run')
            self.assertFalse(self.closed('0002'))
            self.assertIsNone(p.poll(), 'follow exited before the run did')
            self.straw(h2, '0002')
            with open(out, 'w') as fh:
                fh.write('{"result": {}}\n')
            self.assertEqual(p.wait(timeout=60), 0)
            self.assertTrue(self.closed('0002'))
        finally:
            if p.poll() is None:
                p.kill()

    def test_follow_waits_out_a_held_lock_for_its_last_pass(self):
        out = os.path.join(self.tmp.name, 'run.output')
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        self.hold_lock()
        with open(out, 'w') as fh:
            fh.write('{"result": {}}\n')
        p = subprocess.Popen(['bash', BIN, '--queue', '--follow', out], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, env=self.env)
        try:
            time.sleep(3)
            self.assertIsNone(p.poll(), 'follow gave up on a held lock')
            self.assertFalse(self.closed('0001'))
            self.g('update-ref', '-d', 'refs/locks/merge-queue')
            self.assertEqual(p.wait(timeout=60), 0)
            self.assertTrue(self.closed('0001'))
        finally:
            if p.poll() is None:
                p.kill()

    def test_a_held_branch_waits_and_the_pass_commits_the_records_in_hq(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        self.record('write', 'hold', '0001', data='held 0001: settled in x\n')
        r = self.queue()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn('0001: held 0001: settled in x; skipped', r.stdout)
        self.assertFalse(self.closed('0001'))
        tracked = subprocess.run(['git', '-C', self.hq, 'ls-files'], capture_output=True, text=True).stdout
        self.assertIn('runs/t/nodes/0001/hold', tracked)
        self.assertIn(f'runs/t/nodes/0001/review/{h}', tracked)

    def test_a_branch_that_fails_gets_a_queue_record(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001')
        self.straw(h, '0001')
        with open(self.cfg, 'a') as fh:
            fh.write('FULL_TESTS=false\n')
        r = self.queue()
        self.assertEqual(r.returncode, 21, r.stdout)   # the suite fails on main too
        rc, rec = self.record('show', 'queue', '0001')
        self.assertEqual(rc, 0)
        self.assertTrue(rec.startswith('failed 0001\nhead: ' + h), rec)

    # --ratify

    def ratify(self, id, commit, head):
        return subprocess.run(['bash', BIN, '--ratify', id, commit, head], capture_output=True,
                              text=True, env=self.env, timeout=60)

    def test_a_ratified_head_lands_as_built(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001', 'approve {id}: ok\n- HOLD: D7 a provisional choice')
        self.straw(h, '0001')
        self.assertIn('nothing approved waits', self.queue().stdout)
        settled = self.g('rev-parse', 'main')
        r = self.ratify('0001', settled, h)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.queue().returncode, 0)
        self.assertTrue(self.closed('0001'))
        self.assertFalse(self.ratified('0001'))

    def test_a_ratification_holds_only_for_its_head(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001', 'approve {id}: ok\nDECISION: which format')
        self.straw(h, '0001')
        self.assertEqual(self.ratify('0001', 'main', h).returncode, 0)
        h2 = self.commit_on('0001', 'b')
        self.review(h2, '0001', 'approve {id}: ok\nDECISION: which format')
        self.straw(h2, '0001')
        self.assertIn('nothing approved waits', self.queue().stdout)
        self.assertFalse(self.closed('0001'))

    def test_ratify_refuses_a_head_no_whole_branch_straw_man_cleared(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001', 'approve {id}: ok\nHOLD: D7 x')
        for word in ('block', 'delta-clear'):
            self.straw(h, '0001', word)
            r = self.ratify('0001', 'main', h)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn('no clear straw-man note', r.stdout)
        self.assertFalse(self.ratified('0001'))


    def test_ratify_refuses_a_branch_moved_past_the_head_the_pm_read(self):
        h = self.commit_on('0001', 'a')
        self.review(h, '0001', 'approve {id}: ok\nHOLD: D7 x')
        self.straw(h, '0001')
        h2 = self.commit_on('0001', 'b')
        self.review(h2, '0001', 'approve {id}: ok\nHOLD: D8 y')
        self.straw(h2, '0001')
        r = self.ratify('0001', 'main', h)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('not ratified', r.stdout)
        self.assertFalse(self.ratified('0001'))


if __name__ == '__main__':
    unittest.main()
