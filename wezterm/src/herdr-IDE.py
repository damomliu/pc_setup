#!/usr/bin/env python3
"""Open Fresh or TTT from a Herdr popup in a right split or a new tab."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from herdr_recording import allow_tab_focus, show_recording_notice


def herdr(*args):
    result = subprocess.run(
        [os.environ["HERDR_BIN_PATH"], *args], capture_output=True, text=True
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    if args[:2] == ("pane", "run"):
        return
    data = json.loads(result.stdout)
    if "error" in data:
        raise RuntimeError(str(data["error"]))
    return data["result"]


def open_editor(editor, tab):
    pane_id = os.environ["HERDR_ACTIVE_PANE_ID"]
    panes = herdr("pane", "list")["panes"]
    source = next((p for p in panes if p["pane_id"] == pane_id), None)
    if source is None:
        raise RuntimeError(f"找不到目前的 pane: {pane_id}")
    cwd = source.get("cwd")
    if editor == "ttt":
        workspaces = herdr("workspace", "list")["workspaces"]
        workspace = next((w for w in workspaces if w["workspace_id"] == source["workspace_id"]), {})
        worktree = workspace.get("worktree") or {}
        cwd = worktree.get("checkout_path") or cwd
    cwd = Path(cwd or Path.home())
    if not cwd.is_dir():
        raise RuntimeError(f"找不到工作目錄: {cwd}")
    executable = shutil.which(str(Path.home() / ".local/bin" / editor)) or shutil.which(editor)
    if not executable:
        raise RuntimeError(f"找不到 {editor}, 請檢查 ~/.local/bin/{editor} 或 PATH")

    if tab:
        with allow_tab_focus() as focus:
            created = herdr("tab", "create", "--workspace", source["workspace_id"],
                            "--cwd", str(cwd), "--focus" if focus else "--no-focus")
        target = created["root_pane"]
    else:
        created = herdr("pane", "split", "--pane", pane_id, "--direction", "right",
                        "--cwd", str(cwd), "--focus")
        target = created["pane"]
    herdr("pane", "run", target["pane_id"], f"{shlex.quote(executable)} && exit")
    if tab and not focus:
        show_recording_notice()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tab", action="store_true")
    parser.add_argument("--editor", choices=("fresh", "ttt"), default="fresh")
    args = parser.parse_args()
    try:
        open_editor(args.editor, args.tab)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f"開啟 {args.editor} 失敗: {error}", file=sys.stderr)
        if sys.stdin.isatty():
            input("按 Enter 關閉。")
        sys.exit(1)
