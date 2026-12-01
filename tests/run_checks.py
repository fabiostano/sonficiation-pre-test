"""Run the design and oTree flow checks in a separate database."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    original_directory = Path.cwd()
    os.environ['OTREE_IN_MEMORY'] = '1'
    os.environ.pop('OTREE_EPHEMERAL', None)
    with tempfile.TemporaryDirectory(prefix='auditory-pretest-checks-', ignore_cleanup_errors=True) as temporary:
        workspace = Path(temporary)
        for name in ['settings.py', 'intro', 'stimulus_test', 'outro', '_templates', '_static']:
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, workspace / name)
            else:
                shutil.copy2(source, workspace / name)
        os.chdir(workspace)
        try:
            from otree.main import setup
            setup()
            suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'), pattern='test_*.py')
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            from otree.database import sqlite_disk_conn
            sqlite_disk_conn.close()
        finally:
            os.chdir(original_directory)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
