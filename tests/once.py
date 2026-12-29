"""What takes a while to make and is the same for every test. `run.py` has the processes that it starts share it, and otherwise each has its own."""
import atexit
import fcntl
import os
from pathlib import Path
import shutil
import tempfile

from run import SHARED


def once(name, make):
    """The folder of this name. Whoever comes first fills it with `make`, and the others wait until it is whole."""
    if SHARED not in os.environ:
        os.environ[SHARED] = tempfile.mkdtemp()
        atexit.register(shutil.rmtree, os.environ[SHARED])
    place = Path(os.environ[SHARED]).resolve() / name
    with open(f"{place}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not place.is_dir():
            half = Path(tempfile.mkdtemp(dir=place.parent))
            make(half)
            half.rename(place)
    return place
