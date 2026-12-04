#!/usr/bin/env python3
"""Herdr popup: 在右側 split(--tab 則為新 tab)開 Yazi.

focused pane 正在 ssh 時以 ssh -t 直接執行遠端 yazi (起點為 --default-path, 遠端不存在則 home;
遠端沒有 yazi 時顯示訊息), 否則開本機 cwd.
部署至 ~/.config/herdr/herdr-yazi.py, 與 herdr_ssh_remote.py 同目錄; 本機需要 yazi.
用法: herdr-yazi.py [--default-path PATH] [--tab]
"""
import argparse
import json
import os
import re
import select
import shlex
import shutil
import subprocess
import sys
import termios
import tty
import unicodedata
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from herdr_recording import allow_tab_focus, show_recording_notice  # noqa: E402
from herdr_ssh_remote import remote_probe, remote_run_command, ssh_host  # noqa: E402

POPUP_TITLE = "開啟 Yazi"
# --tab: 在新 tab 開 Yazi, 由 main() 設定
OPEN_IN_TAB = False


def clear_popup():
    width = max(1, shutil.get_terminal_size().columns - 1)
    return "\033[H\033[2J" + "\033[1;96m" + fit(POPUP_TITLE, width) + "\033[0m\r\n\r\n"


@contextmanager
def terminal():
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        print("\033[?1049h\033[?25l", end="", flush=True)
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)


def read_key():
    fd = sys.stdin.fileno()
    char = os.read(fd, 1)
    if not char:
        raise EOFError()
    if char in (b"\r", b"\n"):
        return "enter"
    if char != b"\x1b":
        return "other"
    # 方向鍵等 escape sequence 不是 Esc
    return "other" if select.select([fd], [], [], 0.04)[0] and os.read(fd, 16) else "esc"


def fit(text, width):
    clean = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(text))
    result, used = "", 0
    for char in clean:
        size = 0 if unicodedata.combining(char) else (2 if unicodedata.east_asian_width(char) in "WF" else 1)
        if used + size > width:
            break
        result += char
        used += size
    return result


def new_pane(cli, pane):
    """在右側 split 或新 tab 開 pane, 回傳 pane ID 與是否在背景開啟."""
    home = os.path.expanduser("~")
    if OPEN_IN_TAB:
        workspace = os.environ.get("HERDR_ACTIVE_WORKSPACE_ID")
        args = ["tab", "create", "--cwd", home]
        if workspace:
            args += ["--workspace", workspace]
        with allow_tab_focus() as focus:
            created = cli(*args, "--focus" if focus else "--no-focus")["root_pane"]
        return created["pane_id"], not focus
    created = cli("pane", "split", "--pane", pane, "--direction", "right", "--cwd", home, "--focus")["pane"]
    return created["pane_id"], False


def pane_run(pane, command):
    # pane run 的輸出不是 JSON, 只看 exit code
    result = subprocess.run([os.environ["HERDR_BIN_PATH"], "pane", "run", pane, command], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def open_browser(cli, pane, default_path):
    """focused pane 正在 ssh 時開遠端 yazi, 否則以該 pane 的 cwd 開本機 Yazi."""
    host = ssh_host(cli, pane)
    if not host:
        cwd = next((p.get("cwd") for p in cli("pane", "list")["panes"] if p["pane_id"] == pane), None)
        # 不用 --cwd: 先在 home 開 pane 再 cd, 正常退出後關閉該 pane
        command = "cd -- " + shlex.quote(cwd or os.path.expanduser("~")) + " && yazi && exit"
    else:
        print(clear_popup() + f"host: {host}\r\n檢查遠端 ...", flush=True)
        probe = remote_probe(host, "yazi", default_path)
        if not probe["tool"]:
            raise RuntimeError(f"遠端 {host} 找不到 yazi")
        command = remote_run_command(host, probe["dir"], probe["tool"])
    destination, background = new_pane(cli, pane)
    pane_run(destination, command)
    if background:
        show_recording_notice()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--default-path", default="")
    parser.add_argument("--tab", action="store_true", help="在新 tab 開 Yazi(預設為右側 split)")
    args = parser.parse_args()
    global OPEN_IN_TAB
    OPEN_IN_TAB = args.tab
    binary = os.environ["HERDR_BIN_PATH"]
    pane = os.environ["HERDR_ACTIVE_PANE_ID"]

    def cli(*cli_args):
        result = subprocess.run([binary, *cli_args], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        data = json.loads(result.stdout)
        if "error" in data:
            raise RuntimeError(str(data["error"]))
        return data["result"]

    open_browser(cli, pane, args.default_path)


if __name__ == "__main__":
    with terminal():
        try:
            main()
        except KeyboardInterrupt:
            pass
        except Exception as error:
            print(clear_popup() + fit(f"失敗： {error}", max(1, shutil.get_terminal_size().columns - 1)) + "\r\n按 Esc 或 Enter 關閉。", end="", flush=True)
            try:
                while read_key() not in ("esc", "enter"):
                    pass
            except (EOFError, KeyboardInterrupt):
                pass
            raise SystemExit(1)
