#!/usr/bin/env python3
"""Confirm and close the other panes, and optionally the other tabs, around the original Herdr pane."""

import json
import os
import re
import shutil
import subprocess
import sys
import termios
import tty
import unicodedata

TITLE = "\033[1;96m關閉 herdr tab 的其他 panes\033[0m"
STATUS_COLORS = {"blocked": "\033[1;91m", "working": "\033[1;93m"}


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


def workspace_panes(invoke, workspace, tab, keep):
    panes = {
        pane["pane_id"]: pane
        for pane in invoke("pane", "list", "--workspace", workspace)["panes"]
        if pane["workspace_id"] == workspace
    }
    if keep not in panes or panes[keep]["tab_id"] != tab:
        raise RuntimeError("無法確認要保留的 pane 仍在原 tab。")
    return panes


def char_width(char):
    return 0 if unicodedata.combining(char) else (2 if unicodedata.east_asian_width(char) in "WF" else 1)


def text_width(text):
    return sum(map(char_width, text))


def clean(text):
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text or "").strip()


def fit(text, width):
    result, used = "", 0
    for char in text:
        used += char_width(char)
        if used > width:
            break
        result += char
    return result


def active_status(item):
    status = item.get("agent_status")
    return status if status in STATUS_COLORS else ""


def colored(status):
    return f"{STATUS_COLORS[status]}{status}\033[0m"


def tab_line(tab, width):
    """Return one line for a tab; only the label is truncated."""
    count = tab["pane_count"]
    plain = f"{count} pane{'' if count == 1 else 's'}"
    status = tab.get("agent_status")
    suffix = shown = plain
    if status and status != "unknown":
        suffix = f"{plain}, {status}"
        shown = f"{plain}, {colored(status) if status in STATUS_COLORS else status}"
    label = fit(clean(tab.get("label")) or tab["tab_id"], max(0, width - text_width(suffix) - 5))
    return f"  {label} ({shown})"


def tab_lines(tabs, width, rows):
    """List tabs in at most `rows` lines, never hiding running agents silently."""
    if len(tabs) <= rows:
        return [tab_line(tab, width) for tab in tabs]
    shown = max(0, rows - 1)
    hidden = tabs[shown:]
    active = [
        f"{sum(active_status(tab) == status for tab in hidden)} {colored(status)}"
        for status in STATUS_COLORS if any(active_status(tab) == status for tab in hidden)
    ]
    note = f" ({', '.join(active)})" if active else ""
    return [tab_line(tab, width) for tab in tabs[:shown]] + [f"  ...另有 {len(hidden)} 個 tabs{note}"]


def run_popup(invoke, read, workspace, tab, keep, size=None):
    print(TITLE)
    closed_tabs = closed_panes = 0
    try:
        if not all((workspace, tab, keep)):
            raise RuntimeError("缺少 Herdr popup 的 tab 或 pane 資訊。")
        columns, rows = size or shutil.get_terminal_size()
        width = max(1, columns - 1)
        panes = workspace_panes(invoke, workspace, tab, keep)
        original = {pane_id: pane["tab_id"] for pane_id, pane in panes.items()}
        siblings = sorted(pane_id for pane_id, tab_id in original.items() if tab_id == tab and pane_id != keep)
        other_ids = set(original.values()) - {tab}
        tabs = []
        if other_ids:
            tabs = [
                item for item in invoke("tab", "list", "--workspace", workspace)["tabs"]
                if item["tab_id"] in other_ids
            ]
            if {item["tab_id"] for item in tabs} != other_ids:
                raise RuntimeError("Tab 清單已變動，請重開 popup。")
        if not siblings and not tabs:
            print("沒有其他 panes 可關閉。按任意鍵離開。", flush=True)
            read()
            return

        name = clean(panes[keep].get("label"))
        plain = [f"保留 {keep}" + (f" ({name})" if name else "")]
        shown = plain.copy()
        if siblings:
            states = [(pane_id, active_status(panes[pane_id])) for pane_id in siblings]
            plain.append("其他 panes: " + ", ".join(p + (f" ({s})" if s else "") for p, s in states))
            shown.append("其他 panes: " + ", ".join(p + (f" ({colored(s)})" if s else "") for p, s in states))
        else:
            plain.append("沒有其他 pane 可關閉")
            shown.append(plain[-1])
        options = []
        if siblings:
            options.append("[Y/O] 關閉其他 panes")
        if tabs:
            options.append("[A] 同時關閉其他 tabs")
        options.append("[其他] 取消")
        if tabs:
            # 扣除標題、tabs 標題、選項和會折行的內容, 選項列才不會被捲出畫面。
            used = 2 + len(options) + sum(-(-text_width(line) // width) for line in plain)
            shown.append("其他 tabs:")
            shown += tab_lines(tabs, width, max(1, rows - used))
        print("\n".join(shown + options), end="", flush=True)

        key = read()
        if siblings and key in (b"y", b"Y", b"o", b"O"):
            close_tabs = []
        elif tabs and key in (b"a", b"A"):
            close_tabs = [item["tab_id"] for item in tabs]
        else:
            return

        # [Y/O] 只比對目前 tab, [A] 比對整個 workspace。
        expected = {p: t for p, t in original.items() if close_tabs or t == tab}
        whole_workspace = bool(close_tabs)

        def verify():
            live = {
                pane_id: pane["tab_id"]
                for pane_id, pane in workspace_panes(invoke, workspace, tab, keep).items()
                if whole_workspace or pane["tab_id"] == tab
            }
            if live != expected:
                raise RuntimeError("Tab 或 pane 清單已變動，請重開 popup。")

        for target in close_tabs:
            verify()
            invoke("tab", "close", target)
            closed_tabs += 1
            expected = {p: t for p, t in expected.items() if t != target}
        for target in siblings:
            verify()
            invoke("pane", "close", target)
            closed_panes += 1
            del expected[target]
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"\r\033[2K操作已停止。已確認關閉 {closed_tabs} 個 tabs、{closed_panes} 個 panes。\n{error}", flush=True)
        print("按任意鍵離開。", flush=True)
        read()


if __name__ == "__main__":
    run_popup(
        invoke_herdr, read_key,
        os.getenv("HERDR_ACTIVE_WORKSPACE_ID"),
        os.getenv("HERDR_ACTIVE_TAB_ID"),
        os.getenv("HERDR_ACTIVE_PANE_ID"),
    )
