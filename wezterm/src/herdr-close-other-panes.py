#!/usr/bin/env python3
"""Confirm and close the other panes in the original Herdr tab."""

import json
import os
import re
import subprocess
import sys
import termios
import tty


def read_key():
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        return os.read(fd, 1)
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, saved)


def invoke_herdr(*args):
    process = subprocess.run(
        [os.environ["HERDR_BIN_PATH"], *args],
        capture_output=True, text=True, encoding="utf-8", timeout=10,
    )
    if process.returncode:
        raise RuntimeError((process.stderr or process.stdout).strip())
    return json.loads(process.stdout)["result"]


def tab_panes(invoke, workspace, tab, keep):
    panes = {
        pane["pane_id"]: pane.get("label")
        for pane in invoke("pane", "list", "--workspace", workspace)["panes"]
        if pane["workspace_id"] == workspace and pane["tab_id"] == tab
    }
    if keep not in panes:
        raise RuntimeError("無法確認要保留的 pane 仍在原 tab。")
    return panes


def run_popup(invoke, read, workspace, tab, keep):
    print("\033[1;96m關閉 herdr tab 的其他 panes\033[0m")
    closed = 0
    try:
        if not all((workspace, tab, keep)):
            raise RuntimeError("缺少 Herdr popup 的 tab 或 pane 資訊。")
        panes = tab_panes(invoke, workspace, tab, keep)
        original = set(panes)
        targets = sorted(original - {keep})
        if not targets:
            print("沒有其他 panes 可關閉。按任意鍵離開。", flush=True)
            read()
            return
        name = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", panes[keep] or "").strip()
        label = f" ({name})" if name else ""
        print(f"保留 {keep}{label}")
        print("將關閉 " + ", ".join(targets))
        print("[Y/O] 關閉, 其他鍵取消", end="", flush=True)
        if read() not in (b"y", b"Y", b"o", b"O"):
            return

        expected = original.copy()
        for pane in targets:
            if set(tab_panes(invoke, workspace, tab, keep)) != expected:
                raise RuntimeError("Pane 清單已變動，請重開 popup。")
            invoke("pane", "close", pane)
            closed += 1
            expected.remove(pane)
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"\r\033[2K操作已停止。已確認關閉 {closed} 個 panes。\n{error}", flush=True)
        print("按任意鍵離開。", flush=True)
        read()


if __name__ == "__main__":
    run_popup(
        invoke_herdr, read_key,
        os.getenv("HERDR_ACTIVE_WORKSPACE_ID"),
        os.getenv("HERDR_ACTIVE_TAB_ID"),
        os.getenv("HERDR_ACTIVE_PANE_ID"),
    )
