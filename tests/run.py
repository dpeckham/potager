#!/usr/bin/env python3
"""Runs the tests, several at once, each in a process of its own. `python3 -m unittest` runs the same ones, one after another.

  tests/run.py                every test
  tests/run.py fast           those in tests/fast. `slow` runs the others
  tests/run.py slow -k NAME   those with NAME in their name. It can be given more than once
  tests/run.py -j 2           two at once. Without it, half as many as there are processors, because a test starts programs of its own
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

TESTS = Path(__file__).resolve().parent
PASSED, SKIPPED = "run.py: passed", "run.py: skipped: "  # a test's last line. Without one it failed, also when its process ended with 0
GRACE = 20  # seconds that a stopped test has to end what it started


class Stopped(Exception):
    """Not a KeyboardInterrupt, after which unittest leaves out the cleanups."""


def stop(*_):
    raise Stopped


def each(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from each(test)
        else:
            yield test


def one(name):
    """Runs a test in this process, and says how it went."""
    signal.signal(signal.SIGTERM, stop)
    result = unittest.TextTestRunner(stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromName(name))
    if result.wasSuccessful():
        print(f"\n{SKIPPED}{result.skipped[0][1]}" if result.skipped else f"\n{PASSED}")


class Tests:
    """The processes that run now."""

    def __init__(self):
        self.running, self.lock, self.stopped = set(), threading.Lock(), False

    def run(self, name):
        """Runs a test beside the others: (what it said, seconds)."""
        start = time.monotonic()
        with tempfile.TemporaryFile("w+", errors="replace") as said:  # not a pipe, which would stay open for as long as anything that the test started
            with self.lock:
                if self.stopped:
                    return "stopped", 0
                child = subprocess.Popen([sys.executable, __file__, "--one", name], stdout=said, stderr=subprocess.STDOUT, start_new_session=True)
                self.running.add(child)
            code = child.wait()
            with self.lock:
                self.running.discard(child)
            said.seek(0)
            text = said.read().strip()
        if not (text.splitlines() or [""])[-1].startswith((PASSED, SKIPPED)):
            text += f"\n(its process ended with {code})"
        return text, time.monotonic() - start

    def stop(self):
        with self.lock:
            self.stopped, left = True, list(self.running)
        for child in left:
            child.terminate()
        until = time.monotonic() + GRACE
        for child in left:
            try:
                child.wait(max(0, until - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()


def main():
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument("which", nargs="?", choices=("fast", "slow"))
    asked.add_argument("-k", action="append", metavar="NAME")
    asked.add_argument("-j", type=int, default=max(1, (os.cpu_count() or 1) // 2), metavar="N")
    asked.add_argument("--one", help=argparse.SUPPRESS)
    asked = asked.parse_args()
    if asked.one:
        return one(asked.one)
    if asked.j < 1:
        sys.exit("-j takes a number from 1")
    loader = unittest.TestLoader()
    loader.testNamePatterns = [f"*{name}*" for name in asked.k] if asked.k else None
    found = list(each(loader.discover(str(TESTS / (asked.which or "")), top_level_dir=str(TESTS))))
    if loader.errors:
        sys.exit("\n".join(loader.errors))
    if not found:
        sys.exit("there are no such tests")
    found.sort(key=lambda test: not getattr(getattr(test, test._testMethodName), "takes_long", False))
    start, tests, failed, skipped, times = time.monotonic(), Tests(), [], [], []
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, stop)
    with ThreadPoolExecutor(asked.j) as pool:
        running = {pool.submit(tests.run, test.id()): test.id() for test in found}
        try:
            for done in as_completed(running):
                name, (text, seconds) = running[done], done.result()
                times.append((seconds, name))
                end = (text.splitlines() or [""])[-1]
                if end.startswith(SKIPPED):
                    skipped.append(name)
                    print(f"skipped: {name}: {end.removeprefix(SKIPPED)}", flush=True)
                elif end != PASSED:
                    failed.append(name)
                    print(f"FAIL: {name}\n{text}\n", flush=True)
        except Stopped:
            for number in (signal.SIGINT, signal.SIGTERM):
                signal.signal(number, signal.SIG_IGN)  # the tests are being stopped already
            tests.stop()
            sys.exit("stopped")
    print("\nThe slowest:", *(f"{seconds:7.1f}s  {name}" for seconds, name in sorted(times, reverse=True)[:5]), sep="\n")
    print(f"\nRan {len(found)} tests in {time.monotonic() - start:.1f}s, {asked.j} at once. {len(failed)} failed, {len(skipped)} skipped", *failed, sep="\n  ")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
