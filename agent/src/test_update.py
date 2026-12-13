"""update.sh 的隔離測試, 不執行真實更新或修改使用者設定."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "update.sh"
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "需要 Node.js 執行腳本中的版本檢查")
class UpdateTests(unittest.TestCase):
    def run_shell(self, body, version="16.13.2", installed="22.23.1"):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".nvm").mkdir()
            (home / ".nvm/nvm.sh").write_text(
                '[ "$1" = --no-use ] || return 99\n'
                'nvm() {\n'
                '  echo "NVM:$*"\n'
                '  [ -n "$INSTALLED_NODE" ] || return 3\n'
                '  export FAKE_NODE="$INSTALLED_NODE"\n'
                '}\n'
            )
            shell = '''
source "$UPDATE_SCRIPT"
node() {
    if [ "$1" = --version ]; then echo "v$FAKE_NODE"; return; fi
    # Run the script's JavaScript against a controlled Node.js version.
    "$TEST_NODE" -e 'Object.defineProperty(process.versions, "node", {value: process.env.FAKE_NODE}); eval(process.argv[1]);' "$2"
}
npx() { echo "NPX:$FAKE_NODE:$*"; return "${NPX_RC:-0}"; }
''' + body
            return subprocess.run(
                ["/bin/bash", "-c", shell],
                env={**os.environ, "HOME": tmp, "UPDATE_SCRIPT": str(SCRIPT),
                     "FAKE_NODE": version, "INSTALLED_NODE": installed,
                     "TEST_NODE": NODE},
                capture_output=True, text=True,
            )

    def test_old_node_switches_only_inside_skills_step(self):
        result = self.run_shell('skills_update; rc=$?; echo "PARENT:$FAKE_NODE"; exit "$rc"')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("NVM:use node", result.stdout)
        self.assertIn("NPX:22.23.1:-y skills update -g -y", result.stdout)
        self.assertIn("PARENT:16.13.2", result.stdout)

    def test_supported_node_is_preserved(self):
        for version in ("22.20.0", "22.23.1", "24.0.0"):
            with self.subTest(version=version):
                result = self.run_shell("skills_update", version=version)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("NVM:", result.stdout)
                self.assertIn(f"NPX:{version}:", result.stdout)

    def test_no_supported_installed_node(self):
        result = self.run_shell("skills_update", installed="20.11.1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("需要 Node.js >=22.20.0", result.stderr)
        self.assertNotIn("NPX:", result.stdout)

    def test_no_nvm_and_old_node(self):
        result = self.run_shell("unset -f nvm; skills_update", version="22.19.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("v22.19.0", result.stderr)
        self.assertNotIn("NPX:", result.stdout)

    def test_nvm_failure(self):
        result = self.run_shell("skills_update", installed="")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("NPX:", result.stdout)

    def test_failed_update_is_recorded_and_next_step_runs(self):
        result = self.run_shell('''
NPX_RC=7
step skills skills_update
step next echo NEXT
printf 'FAILED:%s\\n' "${failed[@]}"
''')
        self.assertIn("NEXT", result.stdout)
        self.assertIn("FAILED:skills", result.stdout)

    def test_homebrew_failure_keeps_status_and_shows_version(self):
        result = self.run_shell('''
brew() { if [ "$1" = --prefix ]; then echo /mock; else return 17; fi; }
realpath() { echo /mock/bin/claude; }
claude() { echo '2.1.332 (Claude Code)'; }
claude_update
''')
        self.assertEqual(result.returncode, 17)
        self.assertIn("2.1.332 (Claude Code)", result.stderr)
        self.assertIn("後續處理失敗", result.stderr)

    def test_homebrew_success(self):
        result = self.run_shell('''
brew() { if [ "$1" = --prefix ]; then echo /mock; else return 0; fi; }
realpath() { echo /mock/bin/claude; }
claude() { echo UNEXPECTED; }
claude_update
''')
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("UNEXPECTED", result.stdout)
        self.assertNotIn("警告", result.stderr)


if __name__ == "__main__":
    unittest.main()
