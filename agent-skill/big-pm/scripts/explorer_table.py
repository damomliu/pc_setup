"""擷取 HERMES 最後一組 EXPLORER-BEGIN / EXPLORER-END 之間的派工表。

用法:
    python explorer_table.py <Herdr agent alias>   讀該 agent 的 pane
    python explorer_table.py -                     從 stdin 讀 (UTF-8)

只輸出派工表 (最多 60 行), 不輸出畫面其他內容. 找不到完整的一組標記時 exit 1.
"""
import re
import subprocess
import sys

MAX_LINES = 60


def extract(text):
    """回傳最後一組完整標記的內容 (含標記), 沒有就回傳空字串."""
    # 中間不得再出現 BEGIN, 避免把未結束的舊區塊和後面的區塊併在一起
    blocks = re.findall(r"EXPLORER-BEGIN(?:(?!EXPLORER-BEGIN).)*?EXPLORER-END", text, re.S)
    return "\n".join(blocks[-1].splitlines()[:MAX_LINES]) if blocks else ""


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    if argv[1] == "-":
        raw = sys.stdin.buffer.read()
    else:
        proc = subprocess.run(
            ["herdr", "agent", "read", argv[1], "--source", "recent-unwrapped", "--lines", "200"],
            capture_output=True)
        if proc.returncode != 0:
            sys.stderr.buffer.write(proc.stderr)
            return 2
        raw = proc.stdout
    table = extract(raw.decode("utf-8", errors="replace"))
    if not table:
        print("找不到完整的 EXPLORER-BEGIN / EXPLORER-END", file=sys.stderr)
        return 1
    print(table)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv))
