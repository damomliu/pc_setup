"""Coordinate tab focus with WSL recordings through a shared lock file."""

import fcntl
import os
import select
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path


LOCK_CONFIG = Path.home() / ".config/herdr/recording-lock-path"
RECORDER_FD = 8
RECORDER_WAIT_SECONDS = 5


def lock_path():
    path = Path(LOCK_CONFIG.read_text(encoding="utf-8").rstrip("\r\n"))
    if not path.is_absolute():
        raise ValueError(f"Expected an absolute path in {LOCK_CONFIG}")
    return path


@contextmanager
def allow_tab_focus():
    with ExitStack() as stack:
        try:
            lock = stack.enter_context(lock_path().open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except FileNotFoundError:
            allowed = True
        except (OSError, ValueError):
            allowed = False
        else:
            allowed = True
        yield allowed


def recording_in_progress():
    try:
        info = lock_path().stat()
        locks = Path("/proc/locks").read_text(encoding="ascii").splitlines()
    except (OSError, ValueError):
        return False
    identity = f"{os.major(info.st_dev):02x}:{os.minor(info.st_dev):02x}:{info.st_ino}"
    # The recorder takes a shared (READ) lock; other launchers use an exclusive lock.
    for line in locks:
        fields = line.split()
        if len(fields) >= 6 and fields[2:4] == ["ADVISORY", "READ"] and fields[5] == identity:
            return True
    return False


def show_recording_notice():
    if not recording_in_progress():
        return
    print("\033[H\033[2J錄影中、請手動跳頁\r\n按任意鍵繼續", end="", flush=True)
    fd = sys.stdin.fileno()
    if select.select([fd], [], [], 2)[0]:
        os.read(fd, 1)


def wait_for_lock(operation, busy_error, deadline):
    while True:
        try:
            return operation()
        except busy_error as error:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Timed out waiting for the recording lock") from error
            time.sleep(min(0.05, remaining))


def exec_recorder(args):
    path = lock_path()
    deadline = time.monotonic() + RECORDER_WAIT_SECONDS
    fd = wait_for_lock(lambda: os.open(path, os.O_WRONLY), PermissionError, deadline)
    try:
        wait_for_lock(lambda: fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB), BlockingIOError, deadline)
        if fd != RECORDER_FD:
            os.dup2(fd, RECORDER_FD)
        os.set_inheritable(RECORDER_FD, True)
        try:
            os.execv(args[0], args)
        finally:
            if fd != RECORDER_FD:
                os.close(RECORDER_FD)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        exec_recorder(sys.argv[1:])
    except FileNotFoundError as error:
        sys.exit(f"找不到錄影設定或檔案: {error}. 請見 recordings.md.")
    except (OSError, ValueError) as error:
        sys.exit(f"無法啟動錄影: {error}")
