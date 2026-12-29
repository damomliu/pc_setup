"""big-pm/scripts/explorer_table.py 的測試 (標準函式庫 unittest).

用法: python agent-skill/test_explorer_table.py
"""
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "big-pm" / "scripts" / "explorer_table.py"

ECHO = "EXPLORER-BEGIN\n| index | 預計修改的檔案 |\n未確定:<最多 3 項>\nEXPLORER-END\n"
TABLE = "EXPLORER-BEGIN\n| #597 | src/a.py |\n| #598 | src/登入.py |\n未確定:無\nEXPLORER-END"


def run(text):
    return subprocess.run([sys.executable, str(SCRIPT), "-"], input=text.encode("utf-8"), capture_output=True)


def out(proc):
    return proc.stdout.decode("utf-8").replace("\r\n", "\n").strip()


class ExplorerTableTest(unittest.TestCase):
    def test_last_block_only(self):
        proc = run(ECHO + "搜尋結果 def foo(): pass\n" + TABLE + "\n> 輸入框\n")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(out(proc), TABLE)

    def test_unfinished_block_is_ignored(self):
        proc = run(TABLE + "\nEXPLORER-BEGIN\n| #599 | 還沒寫完")
        self.assertEqual(out(proc), TABLE)

    def test_unfinished_block_not_merged_with_next(self):
        self.assertEqual(out(run("EXPLORER-BEGIN\n中斷\n" + TABLE)), TABLE)

    def test_missing_markers(self):
        proc = run("沒有標記")
        self.assertEqual((proc.returncode, out(proc)), (1, ""))

    def test_truncated_to_60_lines(self):
        proc = run("EXPLORER-BEGIN\n" + "列\n" * 100 + "EXPLORER-END")
        self.assertEqual(len(out(proc).splitlines()), 60)


if __name__ == "__main__":
    unittest.main()
