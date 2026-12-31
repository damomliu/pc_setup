"""Regression tests for confirming and closing panes and tabs around one Herdr pane."""

import contextlib
import importlib.util
import io
from pathlib import Path
import re
import unittest

spec = importlib.util.spec_from_file_location(
    "close_other_panes", Path(__file__).with_name("herdr-close-other-panes.py"))
popup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(popup)

PANES = ("pane", "list", "--workspace", "w1")
TABS = ("tab", "list", "--workspace", "w1")


class FakeHerdr:
    """In-memory workspace; `layout` maps tab IDs to pane IDs."""

    def __init__(self, layout, statuses=None, keep_label=None, fail_on=None, on_list=None):
        self.layout = {tab: list(panes) for tab, panes in layout.items()}
        self.statuses = statuses or {}
        self.keep_label = keep_label
        self.fail_on = fail_on
        self.on_list = on_list or {}
        self.calls = []
        self.lists = 0

    def __call__(self, *args):
        self.calls.append(args)
        if args == PANES:
            self.lists += 1
            self.on_list.get(self.lists, lambda layout: None)(self.layout)
            return {"panes": [
                {"workspace_id": "w1", "tab_id": tab, "pane_id": pane,
                 "agent_status": self.statuses.get(pane, "unknown"),
                 "label": self.keep_label if pane == "keep" else None}
                for tab, panes in self.layout.items() for pane in panes
            ] + [{"workspace_id": "w2", "tab_id": "w2:t1", "pane_id": "foreign"}]}
        if args == TABS:
            return {"tabs": [
                {"workspace_id": "w1", "tab_id": tab, "label": f"label {tab}", "pane_count": len(panes),
                 "agent_status": self.statuses.get(tab, "unknown")}
                for tab, panes in self.layout.items()
            ]}
        kind, action, target = args
        assert action == "close"
        if target == self.fail_on:
            raise RuntimeError("close failed")
        if kind == "tab":
            del self.layout[target]
        else:
            next(panes for panes in self.layout.values() if target in panes).remove(target)
        return {}

    @property
    def closed(self):
        return [(args[0], args[2]) for args in self.calls if args[1] == "close"]


class CloseOtherPanesTests(unittest.TestCase):
    def run_popup(self, keys, layout, size=(80, 24), **options):
        keys = iter(keys)
        herdr = FakeHerdr(layout, **options)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            popup.run_popup(herdr, lambda: next(keys), "w1", "t1", "keep", size)
        return herdr, output.getvalue()

    def test_yo_closes_only_siblings_and_rechecks_before_each_close(self):
        for key in (b"y", b"Y", b"o", b"O"):
            with self.subTest(key=key):
                herdr, _ = self.run_popup([key], {"t1": ["keep", "a", "b"], "t2": ["c"]})
                self.assertEqual(herdr.calls, [PANES, TABS, PANES, ("pane", "close", "a"),
                                               PANES, ("pane", "close", "b")])

    def test_a_closes_other_tabs_then_siblings(self):
        for key in (b"a", b"A"):
            with self.subTest(key=key):
                herdr, output = self.run_popup([key], {"t1": ["keep", "a"], "t2": ["b", "c"], "t3": ["d"]})
                self.assertEqual(herdr.closed, [("tab", "t2"), ("tab", "t3"), ("pane", "a")])
                self.assertEqual(herdr.layout, {"t1": ["keep"]})
                self.assertEqual(herdr.lists, 4)
                self.assertTrue(output.endswith("[Y/O] 關閉其他 panes\n[A] 同時關閉其他 tabs\n[其他] 取消"))

    def test_a_is_unavailable_without_other_tabs(self):
        herdr, output = self.run_popup([b"a"], {"t1": ["keep", "a"]})
        self.assertEqual(herdr.calls, [PANES])
        self.assertNotIn("[A]", output)
        self.assertNotIn("其他 tabs", output)

    def test_single_pane_only_offers_tabs(self):
        layout = {"t1": ["keep"], "t2": ["b"]}
        for key in (b"y", b"o", b"O"):
            with self.subTest(key=key):
                herdr, output = self.run_popup([key], layout)
                self.assertEqual(herdr.closed, [])
                self.assertIn("沒有其他 pane 可關閉", output)
                self.assertNotIn("[Y/O]", output)
        herdr, _ = self.run_popup([b"a"], layout)
        self.assertEqual(herdr.closed, [("tab", "t2")])

    def test_other_keys_cancel(self):
        for key in (b"", b"\r", b"\x1b", b"\x03", b"n", b"O\n", b"\x19", b"\x01"):
            with self.subTest(key=key):
                herdr, _ = self.run_popup([key], {"t1": ["keep", "a"], "t2": ["b"]})
                self.assertEqual(herdr.calls, [PANES, TABS])

    def test_nothing_to_close_shows_message(self):
        herdr, output = self.run_popup([b"y"], {"t1": ["keep"]})
        self.assertEqual(herdr.calls, [PANES])
        self.assertIn("沒有其他 panes 可關閉", output)

    def test_missing_or_moved_keep_pane_aborts(self):
        for layout in ({"t1": ["a"]}, {"t1": ["a"], "t2": ["keep"]}):
            with self.subTest(layout=layout):
                herdr, output = self.run_popup([b"\r"], layout)
                self.assertEqual(herdr.closed, [])
                self.assertIn("無法確認", output)

    def test_keep_label_is_optional_and_sanitized(self):
        for name, expected in ((None, "保留 keep\n"), ("工作\n區", "保留 keep (工作 區)\n")):
            with self.subTest(name=name):
                _, output = self.run_popup([b"n"], {"t1": ["keep", "a"]}, keep_label=name)
                self.assertIn(expected, output)

    def test_change_in_current_tab_aborts_both_actions(self):
        for key in (b"y", b"a"):
            with self.subTest(key=key):
                herdr, output = self.run_popup(
                    [key, b"\r"], {"t1": ["keep", "a"], "t2": ["b"]},
                    on_list={2: lambda layout: layout["t1"].append("new")})
                self.assertEqual(herdr.closed, [])
                self.assertIn("清單已變動", output)

    def test_change_in_other_tab_aborts_only_a(self):
        for change in (lambda layout: layout["t2"].append("new"), lambda layout: layout.update(t3=["new"])):
            layout = {"t1": ["keep", "a"], "t2": ["b"]}
            herdr, output = self.run_popup([b"a", b"\r"], layout, on_list={2: change})
            self.assertEqual(herdr.closed, [])
            self.assertIn("清單已變動", output)
            herdr, _ = self.run_popup([b"y"], layout, on_list={2: change})
            self.assertEqual(herdr.closed, [("pane", "a")])

    def test_failure_reports_confirmed_tabs_and_panes(self):
        layout = {"t1": ["keep", "a", "b"], "t2": ["c"], "t3": ["d"]}
        for target, expected in (("t3", "1 個 tabs、0 個 panes"), ("b", "2 個 tabs、1 個 panes")):
            with self.subTest(target=target):
                herdr, output = self.run_popup([b"a", b"\r"], layout, fail_on=target)
                self.assertEqual(herdr.closed[-1][1], target)
                self.assertIn(f"已確認關閉 {expected}", output)

    def test_running_agents_are_highlighted(self):
        _, output = self.run_popup(
            [b"n"], {"t1": ["keep", "a", "b"], "t2": ["c"], "t3": ["d", "e"]},
            statuses={"a": "working", "b": "idle", "t2": "blocked", "t3": "idle"})
        self.assertIn("其他 panes: a (\033[1;93mworking\033[0m), b\n", output)
        self.assertIn("  label t2 (1 pane, \033[1;91mblocked\033[0m)\n", output)
        self.assertIn("  label t3 (2 panes, idle)\n", output)

    def test_long_tab_list_keeps_options_on_screen(self):
        layout = {"t1": ["keep", "a"], **{f"x{i}": [f"p{i}"] for i in range(20)}}
        _, output = self.run_popup([b"n"], layout, size=(40, 12), statuses={"x19": "working"})
        plain = re.sub(r"\033\[[\d;]*m", "", output)
        self.assertEqual(len(plain.split("\n")), 12)
        self.assertIn("...另有 16 個 tabs (1 working)", plain)
        self.assertTrue(plain.endswith("[其他] 取消"))

    def test_wide_label_is_truncated_to_one_row(self):
        line = popup.tab_line({"tab_id": "t2", "label": "測試" * 30, "pane_count": 2, "agent_status": "idle"}, 39)
        self.assertLessEqual(popup.text_width(line), 39)
        self.assertTrue(line.endswith("(2 panes, idle)"))


if __name__ == "__main__":
    unittest.main()
