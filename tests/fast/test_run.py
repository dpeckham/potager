"""That `run.py` says so when a test fails, however it fails."""
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

RUN = Path(__file__).resolve().parents[1] / "run.py"
TESTS = """import atexit, os, unittest
class T(unittest.TestCase):
    def test_right(self): pass
    def test_wrong(self): self.assertEqual(1, 2)
    def test_gone(self): os._exit(0)
    def test_late(self): atexit.register(os._exit, 3)
    @unittest.skip("not\\nhere")
    def test_skipped(self): pass
    @unittest.skip("")
    def test_unsaid(self): pass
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
        for name, code, said in (("right", 0, "0 failed"), ("wrong", 1, "1 != 2"), ("gone", 1, "ended with 0"), ("late", 1, "ended with 3"), ("skipped", 0, "not here"),
                                 ("unsaid", 0, "1 skipped"), ("better", 1, "UNEXPECTED SUCCESS"), ("nothing", 1, "no such tests")):
            with self.subTest(name):
                ended, told = self.ran(TESTS, "-k", name)
                self.assertEqual(ended, code, told)
                self.assertIn(said, told)

    def test_one_that_ends_its_process_fails_alone(self):
        ended, told = self.ran(TESTS, "-k", "gone", "-k", "right")
        self.assertEqual(ended, 1, told)
        self.assertIn("Ran 2 tests", told)
        self.assertIn("1 failed", told)

    def test_what_is_stopped_cleans_up_and_nothing_else_starts(self):
        (self.at / "fast/test_it.py").write_text(f"""import pathlib, time, unittest
AT = pathlib.Path({str(self.at)!r})
class T(unittest.TestCase):
    def go(self):
        self.addCleanup((AT / f"{{self._testMethodName}}-ended").touch)
        (AT / f"{{self._testMethodName}}-began").touch()
        time.sleep(60)
    test_a = test_b = go
""")
        running = subprocess.Popen([sys.executable, str(self.at / "run.py"), "-j", "1"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(running.stdout.close)
        self.addCleanup(running.kill)
        until = time.time() + 30
        while not list(self.at.glob("*-began")) and time.time() < until:
            time.sleep(0.05)
        running.send_signal(signal.SIGINT)
        self.assertIn("stopped", running.communicate(timeout=30)[0])
        self.assertEqual((len(list(self.at.glob("*-began"))), len(list(self.at.glob("*-ended")))), (1, 1))

    def test_a_file_that_cannot_be_read_is_no_pass(self):
        ended, told = self.ran("import nothing_like_this\n")
        self.assertEqual(ended, 1, told)
        self.assertIn("nothing_like_this", told)


if __name__ == "__main__":
    unittest.main()
