"""File-based mutex so only one thread/process drives Word COM at a time."""
import os, time
from contextlib import contextmanager

@contextmanager
def word_lock(path="scratch/.word.lock", timeout=180):
    start = time.time()
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd); break
        except FileExistsError:
            if time.time() - start > timeout:
                os.remove(path)          # stale lock
            time.sleep(0.5)
    try:
        yield
    finally:
        try: os.remove(path)
        except FileNotFoundError: pass
