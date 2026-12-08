"""Tests for clear-frontier's bin/clear-detached: it removes only what its archive tag restores.

  python3 -m unittest tests/test_clear_detached.py

CLEAR_DETACHED_BIN overrides the script under test (default: ../skills/clear-frontier/bin/clear-detached).
"""
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get('CLEAR_DETACHED_BIN') or os.path.join(
    HERE, '..', 'skills', 'clear-frontier', 'bin', 'clear-detached')


class ClearDetached(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.repo = os.path.join(self.root, 'repo')
        os.makedirs(self.repo)
        self.g('init', '-q', '-b', 'main')
        for k, v in (('user.name', 't'), ('user.email', 't@t'), ('commit.gpgsign', 'false')):
            self.g('config', k, v)
        with open(os.path.join(self.repo, '.gitignore'), 'w') as fh:
            fh.write('data/\n')
        self.g('add', '.')
        self.g('commit', '-qm', 'start')
        self.head = self.g('rev-parse', 'HEAD')
        self.wt = os.path.join(self.root, 'wt1')
        self.g('worktree', 'add', '-q', '--detach', self.wt)

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *args):
        return subprocess.run(['git', '-C', self.repo, *args], capture_output=True,
                              text=True, check=True).stdout.strip()

    def clear(self):
        r = subprocess.run(['bash', BIN, '--repo', self.repo, '--min-age', '0', '--apply'],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_clean_tree_is_removed_and_its_tip_archived(self):
        out = self.clear()
        self.assertIn(f'removed {self.wt}', out)
        self.assertFalse(os.path.exists(self.wt))
        self.assertEqual(self.g('rev-parse', 'refs/tags/archive/wt/wt1'), self.head)
        clone = os.path.join(self.root, 'clone')   # the tag comes with a clone
        subprocess.run(['git', 'clone', '-q', self.repo, clone], check=True)
        self.assertEqual(subprocess.run(['git', '-C', clone, 'rev-parse', 'archive/wt/wt1'], capture_output=True,
                                        text=True).stdout.strip(), self.head)

    def test_a_tree_with_an_ignored_file_is_kept(self):
        db = os.path.join(self.wt, 'data', 'db')
        os.makedirs(os.path.dirname(db))
        with open(db, 'w') as fh:
            fh.write('local state no commit holds\n')
        out = self.clear()
        self.assertIn(f'kept {self.wt}: ', out)
        self.assertIn('ignored files', out)
        self.assertTrue(os.path.exists(db))


if __name__ == '__main__':
    unittest.main()
