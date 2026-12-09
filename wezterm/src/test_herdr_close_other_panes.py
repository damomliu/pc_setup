"""Regression tests for confirming and closing panes in one Herdr tab."""

import contextlib
import importlib.util
import io
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "close_other_panes", Path(__file__).with_name("herdr-close-other-panes.py"))
popup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(popup)


class CloseOtherPanesTests(unittest.TestCase):
    def run_popup(self, keys, snapshots, fail_on=None, keep_label=None):
        keys = iter(keys)
        snapshots = iter(snapshots)
        calls = []

        def invoke(*args):
            calls.append(args)
            if args[1] == "list":
                return {"panes": [
                    {"workspace_id": "w1", "tab_id": "w1:t1", "pane_id": pane,
                     "label": keep_label if pane == "keep" else None}
                    for pane in next(snapshots)
                ] + [{"workspace_id": "w1", "tab_id": "w1:t2", "pane_id": "other-tab"}]}
            if args[-1] == fail_on:
                raise RuntimeError("close failed")
            return {}

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            popup.run_popup(invoke, lambda: next(keys), "w1", "w1:t1", "keep")
        return calls, output.getvalue()

    def test_confirmation_checks_each_snapshot_and_only_closes_original_siblings(self):
        for key in (b"y", b"Y", b"o", b"O"):
            with self.subTest(key=key):
                original = ["keep", "a", "b"]
                calls, _ = self.run_popup([key], [original, original, ["keep", "b"]])
                query = ("pane", "list", "--workspace", "w1")
                self.assertEqual(calls, [query, query, ("pane", "close", "a"),
                                         query, ("pane", "close", "b")])

    def test_other_keys_cancel_without_requerying_or_closing(self):
        for key in (b"", b"\r", b"\x1b", b"\x03", b"n", b"O\n", b"\x19"):
            with self.subTest(key=key):
                calls, _ = self.run_popup([key], [["keep", "a"]])
                self.assertEqual(calls, [("pane", "list", "--workspace", "w1")])

    def test_missing_keep_pane_aborts(self):
        calls, output = self.run_popup([b"\r"], [["a"]])
        self.assertEqual(len(calls), 1)
        self.assertIn("無法確認", output)

    def test_prompt_shows_optional_keep_label_and_shortcut_hint(self):
        for name, expected in ((None, "保留 keep"), ("工作\n區", "保留 keep (工作 區)")):
            with self.subTest(name=name):
                _, output = self.run_popup([b"n"], [["keep", "a"]], keep_label=name)
                self.assertIn(expected + "\n", output)
                self.assertTrue(output.endswith("[Y/O] 關閉, 其他鍵取消"))

    def test_single_pane_shows_message(self):
        calls, output = self.run_popup([b"y"], [["keep"]])
        self.assertEqual(len(calls), 1)
        self.assertIn("沒有其他 panes 可關閉", output)

    def test_changed_list_aborts_before_first_close(self):
        calls, output = self.run_popup([b"y", b"\r"], [["keep", "a"], ["keep", "a", "b"]])
        self.assertEqual(len(calls), 2)
        self.assertIn("Pane 清單已變動", output)

    def test_close_failure_reports_only_confirmed_closures(self):
        original = ["keep", "a", "b", "c"]
        calls, output = self.run_popup(
            [b"y", b"\r"], [original, original, ["keep", "b", "c"]], fail_on="b")
        self.assertEqual([args[-1] for args in calls if args[1] == "close"], ["a", "b"])
        self.assertIn("已確認關閉 1 個", output)
