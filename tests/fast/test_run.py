"""That `run.py` says so when a test fails, however it fails."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

RUN = Path(__file__).resolve().parents[1] / "run.py"
TESTS = """import os, unittest
class T(unittest.TestCase):
    def test_right(self): pass
    def test_wrong(self): self.assertEqual(1, 2)
    def test_gone(self): os._exit(0)
    @unittest.skip("not here")
    def test_skipped(self): pass
    @unittest.expectedFailure
    def test_better(self): pass
"""


class Run(unittest.TestCase):
    def setUp(self):
        self.at = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.at)
        (self.at / "fast").mkdir()
        (self.at / "fast/__init__.py").touch()
        shutil.copy(RUN, self.at)

    def ran(self, tests, *args):
        (self.at / "fast/test_it.py").write_text(tests)
        done = subprocess.run([sys.executable, str(self.at / "run.py"), "-j", "1", *args], capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def test_only_what_passes_passes(self):
        for name, code, said in (("right", 0, "0 failed"), ("wrong", 1, "1 != 2"), ("gone", 1, "BrokenProcessPool"), ("skipped", 0, "not here"),
                                 ("better", 1, "It should fail, and passed"), ("nothing", 1, "no such tests")):
            with self.subTest(name):
                ended, told = self.ran(TESTS, "-k", name)
                self.assertEqual(ended, code, told)
                self.assertIn(said, told)

    def test_a_file_that_cannot_be_read_is_no_pass(self):
        ended, told = self.ran("import nothing_like_this\n")
        self.assertEqual(ended, 1, told)
        self.assertIn("nothing_like_this", told)


if __name__ == "__main__":
    unittest.main()
