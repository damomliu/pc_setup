#!/usr/bin/env python3
"""Popup menu: move the original pane to a tab or workspace."""
import json
import os
import re
import subprocess
import select
import shutil
import sys
import termios
import tty
import unicodedata
from contextlib import contextmanager


POPUP_TITLE = (sys.argv[1:2] == ["workspace"] and "移動 pane 至 workspace" or "移動 pane 至 tab")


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


def read_key(timeout=None):
    fd = sys.stdin.fileno()
    if not select.select([fd], [], [], timeout)[0]:
        return "resize"
    char = os.read(fd, 1)
    if not char:
        raise EOFError()
    if char != b"\x1b":
        return {b"\r": "enter", b"\n": "enter", b"\x7f": "backspace", b"\x08": "backspace"}.get(char, char.decode("ascii", "ignore"))
    # A lone Escape must close immediately; give an arrow sequence a short
    # inter-byte window. Read from the fd throughout (no buffered stdin).
    sequence = b""
    while select.select([fd], [], [], 0.04)[0]:
        sequence += os.read(fd, 1)
        if len(sequence) > 1 and 0x40 <= sequence[-1] <= 0x7e:
            break
        if len(sequence) >= 16:
            break
    if not sequence:
        return "esc"
    return {b"[A": "up", b"[B": "down", b"OA": "up", b"OB": "down"}.get(sequence, "other")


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


def choose(labels, current, *, new_tab=False, new_workspace=False):
    new_option = new_tab or new_workspace
    selected, digits, message = current + new_tab, "", ""
    hint = ("↑↓ 選擇 / 數字, N, Enter 確認 / Esc 或 Q 取消" if new_option
            else "↑↓ 選擇 / 數字或 Enter 確認 / Esc 或 Q 取消")
    previous = None
    while True:
        width, height = shutil.get_terminal_size((80, 24))
        rows = max(1, height - 5)
        last_tab = len(labels) - 1
        start = max(0, min(min(selected, last_tab) - rows + 1, len(labels) - rows))
        lines = []
        for index in range(start, min(len(labels), start + rows)):
            line = fit(f"{index + 1}. {labels[index]}", max(1, width - 1))
            lines.append(("\033[7m" + line + "\033[0m") if index == selected else line)
        if new_option:
            line = fit("N. 新增 Workspace" if new_workspace else "N. 新增 tab", max(1, width - 1))
            if height < 5:
                lines.clear()
            lines.append(("\033[7m" + line + "\033[0m") if selected == len(labels) else line)
        footer = message or ("編號：" + digits if digits else hint)
        if start > 0 or start + rows < len(labels) or (new_option and height < 5):
            footer = "(more) " + footer
        if height >= (6 if new_option else 5):
            lines.append("")
        lines.append(fit(footer, max(1, width - 1)))
        state = (width, height, selected, digits, message)
        if state != previous:
            print(clear_popup() + "\r\n".join(lines[:max(0, height - 2)]), end="", flush=True)
            previous = state
        key = read_key(0.15)
        if key in ("esc", "q", "Q"):
            return None
        if new_option and key in ("n", "N"):
            return len(labels) + 1
        is_digit = len(key) == 1 and key in "0123456789"
        if key in ("up", "down"):
            digits, message = "", ""
            selected = max(0, min(last_tab + new_option, selected + (-1 if key == "up" else 1)))
        elif key == "backspace":
            digits, message = digits[:-1], ""
        elif is_digit:
            if len(digits) < 100:
                digits += key
            message = ""
        elif key == "enter":
            if digits and not 1 <= int(digits) <= len(labels):
                message = "無效選項，請修改編號或使用方向鍵。"
                continue
            if selected != current:
                return selected + 1
            digits, message = "", ""
        if digits and 1 <= int(digits) <= len(labels):
            selected = int(digits) - 1
            if is_digit and int(digits) * 10 > len(labels):
                if selected != current:
                    return selected + 1
                digits = ""


def workspace_rows(workspaces, current_id):
    ordered = sorted(workspaces, key=lambda workspace: workspace["number"])
    parents = {}
    for workspace in ordered:
        worktree = workspace.get("worktree") or {}
        if worktree.get("repo_key") and not worktree.get("is_linked_worktree"):
            parents.setdefault(worktree["repo_key"], workspace["workspace_id"])

    roots, children = [], {}
    for workspace in ordered:
        worktree = workspace.get("worktree") or {}
        parent = parents.get(worktree.get("repo_key")) if worktree.get("is_linked_worktree") else None
        if parent:
            children.setdefault(parent, []).append(workspace)
        else:
            roots.append(workspace)

    rows = []
    for root in roots:
        rows.append((root, ""))
        rows.extend((child, "> ") for child in children.get(root["workspace_id"], ()))
    return [(workspace["workspace_id"], "(current)" if workspace["workspace_id"] == current_id
             else prefix + workspace["label"]) for workspace, prefix in rows]


def tab_label(label):
    return re.sub(r"^[0-9]+[ \t]+·[ \t]+(?:[◉◐●✓○][ \t]+)?(?=\S)", "", label)


def main():
    binary = os.environ["HERDR_BIN_PATH"]
    pane = os.environ["HERDR_ACTIVE_PANE_ID"]
    workspace = os.environ["HERDR_ACTIVE_WORKSPACE_ID"]
    tab = os.environ["HERDR_ACTIVE_TAB_ID"]

    def cli(*args):
        result = subprocess.run([binary, *args], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        data = json.loads(result.stdout)
        if "error" in data:
            raise RuntimeError(str(data["error"]))
        result = data["result"]
        if "move_result" in result and not result["move_result"].get("changed"):
            raise RuntimeError("Pane was not moved: " + str(result["move_result"].get("reason", "unknown")))
        return result

    def tabs():
        return cli("tab", "list", "--workspace", workspace)["tabs"]

    workspace_mode = sys.argv[1:2] == ["workspace"]
    if workspace_mode:
        rows = workspace_rows(cli("workspace", "list")["workspaces"], workspace)
        current = next((i for i, (workspace_id, _) in enumerate(rows) if workspace_id == workspace), None)
        if current is None:
            raise RuntimeError("Source workspace no longer exists; reopen the menu.")
        choice = choose([label for _, label in rows], current, new_workspace=True)
        if choice is None:
            return
        destination_workspace = rows[choice - 1][0] if choice <= len(rows) else None
    else:
        destinations = sorted((t for t in tabs() if t["workspace_id"] == workspace),
                              key=lambda t: t["number"])
        current = next((i for i, row in enumerate(destinations) if row["tab_id"] == tab), None)
        if current is None:
            raise RuntimeError("Source tab no longer exists; reopen the menu.")
        labels = ["(current)" if i == current else tab_label(row["label"])
                  for i, row in enumerate(destinations)]
        choice = choose(labels, current, new_tab=True)
        if choice is None:
            return
    source = cli("pane", "get", pane)["pane"]
    if (source["pane_id"], source["workspace_id"], source["tab_id"]) != (pane, workspace, tab):
        raise RuntimeError("Source pane moved or no longer exists; reopen the menu.")
    live = tabs()
    if not any(t["tab_id"] == tab and t["workspace_id"] == workspace for t in live):
        raise RuntimeError("Source tab no longer exists; reopen the menu.")
    if workspace_mode:
        if choice == len(rows) + 1:
            cli("pane", "move", pane, "--new-workspace", "--focus")
            return
        destination = cli("workspace", "get", destination_workspace)["workspace"]
        target = destination["active_tab_id"]
        if not target or cli("tab", "get", target)["tab"]["workspace_id"] != destination_workspace:
            raise RuntimeError("Destination active tab no longer exists; reopen the menu.")
        cli("pane", "move", pane, "--tab", target, "--split", "right", "--focus")
        return
    if choice == len(destinations) + 1:
        cli("pane", "move", pane, "--new-tab", "--workspace", workspace, "--focus")
    else:
        target = destinations[choice - 1]["tab_id"]
        if not any(t["tab_id"] == target and t["workspace_id"] == workspace for t in live):
            raise RuntimeError("Destination tab no longer exists; reopen the menu.")
        cli("pane", "move", pane, "--tab", target, "--split", "right", "--focus")


if __name__ == "__main__":
    with terminal():
        try:
            main()
        except KeyboardInterrupt:
            pass
        except Exception as error:
            print(clear_popup() + fit(f"移動失敗： {error}", max(1, shutil.get_terminal_size().columns - 1)) + "\r\n按 Esc 或 Enter 關閉。", end="", flush=True)
            try:
                while read_key() not in ("esc", "enter"):
                    pass
            except (EOFError, KeyboardInterrupt):
                pass
            raise SystemExit(1)
