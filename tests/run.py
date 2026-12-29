#!/usr/bin/env python3
"""Runs the tests, several at once, each on its own. `python3 -m unittest` runs the same ones, one after another.

  tests/run.py                every test
  tests/run.py fast           those in tests/fast. `slow` runs the others
  tests/run.py slow -k NAME   those with NAME in their name. It can be given more than once
  tests/run.py -j 2           two at once. Without it, half as many as there are processors, because a test starts programs of its own
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import io
import multiprocessing
import os
from pathlib import Path
import sys
import time
import unittest

TESTS = Path(__file__).resolve().parent


def each(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from each(test)
        else:
            yield test


def run(name):
    """One test, in a process beside the others: (what went wrong, why it was skipped, seconds)."""
    start = time.monotonic()
    result = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromName(name))
    wrong = [text for _, text in result.failures + result.errors] + ["It should fail, and passed"] * len(result.unexpectedSuccesses)
    return "\n".join(wrong), "".join(why for _, why in result.skipped), time.monotonic() - start


def main():
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument("which", nargs="?", choices=("fast", "slow"))
    asked.add_argument("-k", action="append", metavar="NAME")
    asked.add_argument("-j", type=int, default=max(1, (os.cpu_count() or 1) // 2), metavar="N")
    asked = asked.parse_args()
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
    start, failed, skipped, times = time.monotonic(), [], [], []
    with ProcessPoolExecutor(min(asked.j, len(found)), mp_context=multiprocessing.get_context("spawn")) as pool:
        running = {pool.submit(run, test.id()): test.id() for test in found}
        try:
            for done in as_completed(running):
                name = running[done]
                try:
                    wrong, skip, seconds = done.result()
                except Exception as error:  # the process itself ended
                    wrong, skip, seconds = f"{type(error).__name__}: {error}", "", 0
                times.append((seconds, name))
                if wrong:
                    failed.append(name)
                    print(f"FAIL: {name}\n{wrong}", flush=True)
                elif skip:
                    skipped.append(name)
                    print(f"skipped: {name}: {skip}", flush=True)
        except KeyboardInterrupt:
            pool.shutdown(wait=False, cancel_futures=True)
            sys.exit("stopped")
    print("\nThe slowest:", *(f"{seconds:7.1f}s  {name}" for seconds, name in sorted(times, reverse=True)[:5]), sep="\n")
    print(f"\nRan {len(found)} tests in {time.monotonic() - start:.1f}s, {asked.j} at once. {len(failed)} failed, {len(skipped)} skipped", *failed, sep="\n  ")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
