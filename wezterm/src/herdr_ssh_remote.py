"""Herdr popup helper 共用: 找 focused pane 正在 ssh 的 host, 並以 ssh 探測遠端起點目錄與工具路徑.

由 herdr-yazi.py 與 herdr-git-graph.py import; 部署至 ~/.config/herdr/herdr_ssh_remote.py, 與呼叫端同目錄 (LF).
"""
import os
import re
import shlex
import subprocess

# ssh 需要帶值的 option, 解析 host 時要跳過其值
SSH_VALUE_OPTIONS = set("BbcDEeFIiJLlmOoPpQRSWw")

# 遠端 probe: $1 預設路徑, $2 工具名稱, $3 為 git 時另輸出 repo root.
# 預設路徑不存在則用 home; 工具依序找 PATH, ~/.local/bin, ~/.cargo/bin (非互動 ssh 的 PATH 可能沒有).
REMOTE_PROBE_SCRIPT = "\n".join([
    'if [ -z "$1" ] || ! cd -- "$1" 2>/dev/null; then cd || exit 1; fi',
    'printf "dir=%s\\n" "$(pwd -P)"',
    'found=$(command -v -- "$2" 2>/dev/null)',
    'for candidate in "$found" "$HOME/.local/bin/$2" "$HOME/.cargo/bin/$2"; do',
    '    if [ -n "$candidate" ] && [ -f "$candidate" ] && [ -x "$candidate" ]; then printf "tool=%s\\n" "$candidate"; break; fi',
    'done',
    'if [ "$3" = git ]; then printf "root=%s\\n" "$(git rev-parse --show-toplevel 2>/dev/null)"; fi',
]) + "\n"


def ssh_host(cli, pane):
    """從 pane 的 foreground process 找 ssh 的 host(第一個非 option 參數)."""
    try:
        info = cli("pane", "process-info", "--pane", pane)["process_info"]
    except Exception:
        return ""
    for process in info.get("foreground_processes") or []:
        argv = process.get("argv") or []
        if not argv or os.path.basename(process.get("name") or argv[0]) != "ssh":
            continue
        index = 1
        while index < len(argv):
            arg = argv[index]
            if arg == "--":
                return argv[index + 1] if index + 1 < len(argv) else ""
            if arg.startswith("-") and len(arg) > 1:
                for position, letter in enumerate(arg[1:], 1):
                    if letter in SSH_VALUE_OPTIONS:
                        if position == len(arg) - 1:
                            index += 1
                        break
                index += 1
                continue
            return re.sub(r"^ssh://", "", arg)
    return ""


def remote_probe(host, tool, default_path, git_root=False):
    """以 ssh 執行 probe, 回傳 {"dir", "tool", "root"}; tool/root 找不到時為空字串."""
    remote = " ".join(["sh", "-s", "--", shlex.quote(default_path), shlex.quote(tool), "git" if git_root else "none"])
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "--", host, remote],
                            input=REMOTE_PROBE_SCRIPT, capture_output=True, text=True, encoding="utf-8")
    probe = {"dir": "", "tool": "", "root": ""}
    for line in result.stdout.splitlines():
        match = re.match(r"^(dir|tool|root)=(.*)$", line)
        if match:
            probe[match.group(1)] = match.group(2)
    if result.returncode or not probe["dir"]:
        lines = [line for line in result.stderr.strip().splitlines() if line]
        raise RuntimeError(f"無法連線 {host} 或探測遠端目錄失敗: {lines[-1] if lines else 'exit ' + str(result.returncode)}")
    return probe


def remote_run_command(host, start, tool_path):
    """在 pane 以 ssh -t 執行遠端工具的 shell 指令; 正常結束時關閉 pane."""
    remote = "cd -- " + shlex.quote(start) + " && exec " + shlex.quote(tool_path)
    return "ssh -t -- " + shlex.quote(host) + " " + shlex.quote(remote) + " && exit"
