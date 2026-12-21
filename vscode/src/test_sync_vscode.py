"""以暫存目錄與 mock 驗證同步，不操作本機 VS Code。"""
import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("sync", Path(__file__).resolve().parents[1] / "sync.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class ConfigSourceTests(unittest.TestCase):
    def test_default_config_source(self):
        self.assertEqual(sync.CONFIG, Path(__file__).resolve().parents[1] / "config")


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.config = self.repo / "config"
        self.config.mkdir()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(sync, "CONFIG", self.config))
        self.stack.enter_context(patch.object(sync.Path, "home", return_value=self.root))
        self.stack.enter_context(patch.object(sync.sys, "platform", "darwin"))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        sync.configure_platform()
        (self.config / "extensions.json").write_text('{}')
        for name, _ in sync.FILES:
            (self.config / name).write_text('{"a":1}')

    def test_paths(self):
        self.assertEqual(sync.USER, self.root / "Library/Application Support/Code/User")
        self.assertIn(("keybindings.macos.json", "keybindings.json"), sync.FILES)
        with patch.object(sync.sys, "platform", "win32"), patch.dict(sync.os.environ, APPDATA=str(self.root), LOCALAPPDATA=str(self.root)):
            sync.configure_platform()
            self.assertEqual(sync.USER, self.root / "Code/User")
            self.assertIn(("keybindings.json", "keybindings.json"), sync.FILES)
            with patch.object(sync.Path, "is_file", return_value=True):
                self.assertEqual(sync.find_code(), self.root / "Programs/Microsoft VS Code/bin/code.cmd")

    def test_cli_order_and_missing(self):
        system = Path('/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code')
        user = self.root / 'Applications/Visual Studio Code.app/Contents/Resources/app/bin/code'
        for available, expected in [({system, user}, system), ({user}, user), (set(), Path('/bin/code'))]:
            with patch.object(sync.Path, 'is_file', lambda p: p in available), patch.object(sync.shutil, 'which', return_value='/bin/code'):
                self.assertEqual(sync.find_code(), expected)
        with patch.object(sync.Path, 'is_file', return_value=False), patch.object(sync.shutil, 'which', return_value=None):
            self.assertEqual(sync.main(['--check']), 1)
            self.assertFalse(sync.USER.exists())

    def test_push_pull_check_and_jsonc(self):
        with patch.object(sync, 'find_code', return_value=Path('/mock/code')):
            (self.config / 'keybindings.json').write_text('windows-sentinel')
            with patch.object(sync, 'find_code', side_effect=AssertionError('一般同步不需要 CLI')):
                self.assertEqual(sync.main([]), 0)
            self.assertEqual((sync.USER / 'keybindings.json').read_bytes(), (self.config / 'keybindings.macos.json').read_bytes())
            (sync.USER / 'keybindings.json').write_text('// comment\n{"a":1,}')
            self.assertEqual(sync.main(['--check']), 0)
            (sync.USER / 'keybindings.json').write_text('{"a":2}')
            self.assertEqual(sync.main(['--check-verbose']), 1)
            with patch.object(sync, 'find_code', side_effect=AssertionError('pull 不需要 CLI')):
                self.assertEqual(sync.main(['--pull']), 0)
            self.assertEqual((self.config / 'keybindings.json').read_text(), 'windows-sentinel')
            self.assertEqual((self.config / 'keybindings.macos.json').read_text(), '{"a":2}')
            (self.config / 'keybindings.macos.json').unlink()
            self.assertEqual(sync.main(['--check']), 1)

    def test_windows_keybindings_mapping(self):
        with patch.object(sync.sys, 'platform', 'win32'), patch.dict(sync.os.environ, APPDATA=str(self.root)):
            sync.configure_platform()
            (self.config / 'keybindings.json').write_text('{"windows":true}')
            sync.copy_files(False)
            self.assertEqual((sync.USER / 'keybindings.json').read_text(), '{"windows":true}')
            (sync.USER / 'keybindings.json').write_text('{"windows":false}')
            self.assertEqual(sync.check(False), 1)
            sync.copy_files(True)
            self.assertEqual((self.config / 'keybindings.json').read_text(), '{"windows":false}')
            self.assertEqual(sync.check(False), 0)
            self.assertEqual((self.config / 'keybindings.macos.json').read_text(), '{"a":1}')

    def test_push_missing_source_does_not_create_destination(self):
        (self.config / 'mcp.json').unlink()
        self.assertEqual(sync.main([]), 1)
        self.assertFalse(sync.USER.exists())

    def test_profiles_extensions_and_prune(self):
        (self.config / 'extensions.json').write_text('{"Default":["Publisher.Wanted"],"Python":["python.wanted"]}')
        calls = []
        def run(*args):
            calls.append(args)
            return 'publisher.extra\n' if '--list-extensions' in args else ''
        with patch.object(sync, 'run_code', side_effect=run):
            sync.install_extensions(False)
            self.assertNotIn(('--uninstall-extension', 'publisher.extra'), calls)
            self.assertIn(('--install-extension', 'publisher.wanted'), calls)
            self.assertIn(('--profile', 'Python', '--install-extension', 'python.wanted'), calls)
            calls.clear()
            sync.install_extensions(True)
            self.assertIn(('--uninstall-extension', 'publisher.extra'), calls)
            self.assertIn(('--profile', 'Python', '--uninstall-extension', 'publisher.extra'), calls)

    def test_check_missing_local_file(self):
        sync.copy_files(False)
        (sync.USER / 'settings.json').unlink()
        with patch.object(sync, 'find_code', return_value=Path('/mock/code')):
            self.assertEqual(sync.main(['--check']), 1)

    def test_extension_check_exit_status(self):
        sync.copy_files(False)
        (self.config / 'extensions.json').write_text('{"Default":["publisher.wanted"]}')
        with patch.object(sync, 'find_code', return_value=Path('/mock/code')):
            with patch.object(sync, 'run_code', return_value='publisher.extra\n'):
                self.assertEqual(sync.main(['--check']), 1)
            with patch.object(sync, 'run_code', return_value='PUBLISHER.WANTED\n'):
                self.assertEqual(sync.main(['--check']), 0)

    def test_sshfs_push_check_pull(self):
        settings = '{\n    "a": 1,\n    "b": ["x", "y"]\n}\n'
        (self.config / 'settings.json').write_text(settings)
        configs = [{'name': 'hsp-16b', 'host': 'hsp-16b', 'privateKeyPath': '$USERPROFILE/.ssh/id_ed25519'}]
        (self.config / 'sshfs.json').write_text(sync.json.dumps({'configs': configs}))
        self.assertEqual(sync.main([]), 0)
        user = sync.json.loads((sync.USER / 'settings.json').read_text())
        self.assertEqual(user['b'], ['x', 'y'])
        # macOS 改用 $HOME
        self.assertEqual(user['sshfs.configs'][0]['privateKeyPath'], '$HOME/.ssh/id_ed25519')
        with patch.object(sync, 'find_code', return_value=Path('/mock/code')), patch.object(sync, 'run_code', return_value=''):
            self.assertEqual(sync.main(['--check']), 0)
            (self.config / 'sshfs.json').write_text('{"configs": []}')
            self.assertEqual(sync.main(['--check']), 1)
        self.assertEqual(sync.main(['--pull']), 0)
        # push 寫入的尾段被切掉，原格式保留
        self.assertEqual((self.config / 'settings.json').read_text(), settings)

    def test_sshfs_pull_reserializes_when_not_trailing(self):
        (self.config / 'sshfs.json').write_text('{"configs": []}')
        sync.USER.mkdir(parents=True)
        for name, user_name in sync.FILES:
            (sync.USER / user_name).write_text('{"a":1}')
        (sync.USER / 'settings.json').write_text('{"sshfs.configs": [], "a": 1}')
        sync.copy_files(True)
        self.assertEqual(sync.json.loads((self.config / 'settings.json').read_text()), {'a': 1})

    def test_sshfs_rejects_key_in_repo_settings(self):
        with self.assertRaises(RuntimeError):
            sync.inject_sshfs('{"sshfs.configs": []}', [])
        self.assertEqual(sync.json.loads(sync.inject_sshfs('{}', [{'name': 'x'}])), {'sshfs.configs': [{'name': 'x'}]})

    def test_parse_ipc_conf_and_build(self):
        conf = (
            "# comment\nHost hsp-16a\n  HostName hsp3-16a-2611\nHost uigc-14p4a\n  HostName u14p4a-2611\n"
            "Host uigc* u14p* hsp*\n  User tkk\nHost adlink\n  HostName acd\nHost adlink-web\n  HostName acd\n"
        )
        patterns, aliases = sync.parse_ipc_conf(conf)
        self.assertEqual(patterns, ['uigc*', 'u14p*', 'hsp*'])
        self.assertEqual(aliases, {'hsp3-16a-2611': 'hsp-16a', 'u14p4a-2611': 'uigc-14p4a', 'acd': 'adlink'})
        status = {'Peer': {
            '1': {'DNSName': 'hsp3-16a-2611.x.ts.net.', 'OS': 'linux'},
            '2': {'DNSName': 'u14p4a-2611.x.ts.net.', 'OS': 'linux'},
            '3': {'DNSName': 'u14p9-2611.x.ts.net.', 'OS': 'linux'},
            '4': {'DNSName': 'hsp-16b.x.ts.net.', 'OS': 'linux', 'Online': False},
            '5': {'DNSName': 'nexense-ipc.x.ts.net.', 'OS': 'linux'},
            '6': {'DNSName': 'hsp-win.x.ts.net.', 'OS': 'windows'},
        }}
        peers = sync.tailscale_linux_peers(status)
        configs = sync.build_sshfs_configs(peers, patterns, aliases)
        self.assertEqual([(c['name'], c['host'], c['group']) for c in configs], [
            ('hsp-16a', 'hsp3-16a-2611', 'hsp'),
            ('hsp-16b', 'hsp-16b', 'hsp'),
            ('uigc-14p4a', 'u14p4a-2611', 'uigc'),
        ])
        self.assertEqual(configs[0]['root'], '/opt/aiont-vibration-monitoring')

    def test_sshfs_flag_is_exclusive(self):
        with self.assertRaises(SystemExit):
            sync.parse_args(['--sshfs', '--pull'])

    def test_unsupported_platform_does_not_write(self):
        with patch.object(sync.sys, 'platform', 'linux'), patch.object(sync.shutil, 'copyfile') as copy:
            self.assertEqual(sync.main([]), 1)
            copy.assert_not_called()
            self.assertFalse(sync.USER.exists())


if __name__ == '__main__':
    unittest.main()
