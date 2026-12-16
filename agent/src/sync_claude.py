"""在 repo 的 agent/ 與 Windows、WSL、macOS 之間同步 Claude Code 設定與規則。

預設：repo -> Windows 與 WSL（Windows 執行；--win-only 只同步 Windows）。WSL、macOS 執行時只同步本機。
  claude-settings.json      -> ~/.claude/settings.json（WSL、macOS 版先合併 claude-settings.wsl.json、claude-settings.macos.json）
  claude-keybindings.json   -> ~/.claude/keybindings.json
  claude-statusline.py      -> ~/.claude/statusline.py
  CLAUDE.md                 -> ~/.claude/CLAUDE.md
  claude-pstack-models.md   -> ~/.claude/pstack-models.md
忽略欄位：settings.json 頂層的 model、effortLevel、modelSettings、autoMode。
  比對時排除；推送保留各目標原值、缺值不補入（含首次建立）；Pull 保留 repo 原值、不新增。
Orca 管理項目：settings.json 中 command/args 含 /.orca/ 路徑段的 hook entry、keybindings.json 中 command:orca-* 的 binding。
  比對與差異輸出時排除；推送保留目標上的這些項目（repo 已定義的同 context 同 key 優先）；Pull 不收進 repo。
任何目標內容與 repo 不同時整批中止，不寫入；確認要覆蓋加 --force，要保留本機變更先用 --pull-win / --pull-wsl / --pull-mac 收回。
--pull-wsl、--pull-mac 要求來源 settings.json 等於 repo 合併結果（忽略欄位除外），相同則略過 settings.json，其餘檔案收回。
"""
import sys

sys.dont_write_bytecode = True

import copy  # noqa: E402
import re  # noqa: E402

import sync_common as c  # noqa: E402
from sync_common import PlanItem, SyncError  # noqa: E402

# repo 檔 -> 家目錄下的相對路徑
FILE_MAP = {
    "claude-settings.json": ".claude/settings.json",
    "claude-keybindings.json": ".claude/keybindings.json",
    "claude-statusline.py": ".claude/statusline.py",
    "CLAUDE.md": ".claude/CLAUDE.md",
    "claude-pstack-models.md": ".claude/pstack-models.md",
}
SETTINGS = "claude-settings.json"
OVERLAYS = {"wsl": "claude-settings.wsl.json", "macos": "claude-settings.macos.json"}
# settings.json 的忽略欄位（僅頂層）：model、effortLevel、modelSettings 由 /model、/effort、/autocompact 寫入，
# autoMode 是各機器自己的 auto mode classifier 設定
IGNORE_KEYS = ("model", "effortLevel", "modelSettings", "autoMode")
KEYBINDINGS = "claude-keybindings.json"
# Orca app 在各機器自動寫入的 hook 與 keybinding：比對時排除、推送時保留、Pull 不收進 repo
ORCA_PATH = re.compile(r"[\\/]\.orca[\\/]", re.I)
ORCA_ACTION = "command:orca-"


def is_orca_hook(entry) -> bool:
    """hook entry 的 command 或 args 任一字串含 /.orca/ 路徑段。"""
    if not isinstance(entry, dict):
        return False
    values = [entry.get("command")]
    if isinstance(entry.get("args"), list):
        values += entry["args"]
    return any(isinstance(v, str) and ORCA_PATH.search(v) for v in values)


def _is_orca_action(value) -> bool:
    return isinstance(value, str) and value.startswith(ORCA_ACTION)


def _split_settings(obj: dict):
    """回傳 (移除 Orca entry 後的副本, {event: [只含 Orca entry 的 group]})。"""
    out, orca = copy.deepcopy(obj), {}
    hooks = out.get("hooks")
    if not isinstance(hooks, dict):
        return out, orca
    for ev in list(hooks):
        groups = hooks[ev]
        if not isinstance(groups, list):
            continue
        kept = []
        for g in groups:
            entries = g.get("hooks") if isinstance(g, dict) else None
            mine = [h for h in entries if is_orca_hook(h)] if isinstance(entries, list) else []
            if not mine:
                kept.append(g)
                continue
            orca.setdefault(ev, []).append({**g, "hooks": mine})
            rest = [h for h in entries if not is_orca_hook(h)]
            if rest:
                kept.append({**g, "hooks": rest})
        if ev in orca and not kept:
            del hooks[ev]  # 因移除 Orca 而變空
        else:
            hooks[ev] = kept
    if orca and not hooks:
        del out["hooks"]
    return out, orca


def _split_keybindings(obj: dict):
    """回傳 (移除 Orca binding 後的副本, [只含 Orca binding 的 item])。"""
    out, orca = copy.deepcopy(obj), []
    items = out.get("bindings")
    if not isinstance(items, list):
        return out, orca
    kept = []
    for it in items:
        b = it.get("bindings") if isinstance(it, dict) else None
        mine = {k: v for k, v in b.items() if _is_orca_action(v)} if isinstance(b, dict) else {}
        if not mine:
            kept.append(it)
            continue
        orca.append({**it, "bindings": mine})
        rest = {k: v for k, v in b.items() if not _is_orca_action(v)}
        if rest:
            kept.append({**it, "bindings": rest})
    out["bindings"] = kept
    return out, orca


def split_orca(name: str, obj: dict):
    """依 repo 檔名拆出 Orca 項目；其他檔案回傳 (副本, 空)。"""
    if name == SETTINGS:
        return _split_settings(obj)
    if name == KEYBINDINGS:
        return _split_keybindings(obj)
    return copy.deepcopy(obj), None


def strip_orca(name: str, obj: dict) -> dict:
    return split_orca(name, obj)[0]


def has_orca(name: str, obj: dict) -> bool:
    return bool(split_orca(name, obj)[1])


def keep_orca(name: str, base: dict, local: dict) -> dict:
    """base 去除 Orca 項目後，接回 local 的 Orca 項目（附加在尾端；keybindings 以 base 已定義的同 context 同 key 優先）。"""
    out = strip_orca(name, base)
    orca = split_orca(name, local)[1]
    if not orca:
        return out
    if name == SETTINGS:
        hooks = out.setdefault("hooks", {})
        if not isinstance(hooks, dict):
            return out
        for ev, groups in orca.items():
            if ev not in hooks:
                hooks[ev] = groups
            elif isinstance(hooks[ev], list):
                hooks[ev].extend(groups)
        return out
    items = out.setdefault("bindings", [])
    if not isinstance(items, list):
        return out
    # 用 list 而非 set：context 可能是不可 hash 的型別
    taken = [(it.get("context"), k) for it in items
             if isinstance(it, dict) and isinstance(it.get("bindings"), dict) for k in it["bindings"]]
    for it in orca:
        b = {k: v for k, v in it["bindings"].items() if (it.get("context"), k) not in taken}
        if b:
            items.append({**it, "bindings": b})
    return out


def _loose_in(x, items) -> bool:
    """沿用 PowerShell -in 的語意：字串不分大小寫，其餘依型別與值比較。"""
    for y in items:
        if isinstance(x, str) and isinstance(y, str):
            if x.lower() == y.lower():
                return True
        elif c.canonical(x) == c.canonical(y):
            return True
    return False


def merge_settings(base: dict, over: dict, path: str = "") -> dict:
    """object 遞迴合併；僅頂層 permissions 的直接子陣列取聯集，其餘由 override 取代。"""
    for k, o in over.items():
        b = base.get(k)
        if isinstance(b, dict) and isinstance(o, dict):
            merge_settings(b, o, f"{path}.{k}")
        elif path == ".permissions" and isinstance(b, list) and isinstance(o, list):
            base[k] = list(b) + [x for x in o if not _loose_in(x, b)]
        else:
            base[k] = o
    return base


def merged_settings(repo, overlay: str) -> dict:
    return merge_settings(copy.deepcopy(c.read_json(repo / SETTINGS)), c.read_json(repo / overlay))


def new_plan_item(repo, src: str, target_info) -> PlanItem:
    target = target_info.root / FILE_MAP[src]
    exists = target.exists()
    src_path = repo / src
    if src.endswith(".json"):
        ignore = IGNORE_KEYS if src == SETTINGS else ()
        base = c.read_json(src_path)
        if src == SETTINGS and target_info.kind in OVERLAYS:
            base = merge_settings(base, c.read_json(repo / OVERLAYS[target_info.kind]))
        local = c.read_json(target) if exists else {}
        cmp_local, cmp_base = strip_orca(src, local), strip_orca(src, base)
        same = exists and c.json_same(cmp_local, cmp_base, ignore)
        if ignore:
            out = keep_orca(src, base, local)
            data = c.to_json_bytes(c.join_ignored(out, out, local, ignore))
        elif has_orca(src, local) or has_orca(src, base):
            data = c.to_json_bytes(keep_orca(src, base, local))
        else:
            data = c.read_bytes(src_path)
        state = "missing" if not exists else "same" if same else "differs"
        return PlanItem(target, data, "json", state, c.select_managed(cmp_local, ignore), c.select_managed(cmp_base, ignore))
    data = c.read_bytes(src_path)
    if not exists:
        state, local = "missing", b""
    else:
        local = c.read_bytes(target)
        state = "same" if local == data else "differs"
    return PlanItem(target, data, "text", state, local, data)


def pull(ctx, repo) -> None:
    src = ctx.pull
    skip = ()
    overlay = OVERLAYS.get(src.kind)
    if overlay:
        # WSL／macOS settings.json 須等於 repo 合併結果（忽略欄位除外），否則無法判斷該回收到母版還是專屬檔
        src_settings = src.root / FILE_MAP[SETTINGS]
        if not c.json_same(strip_orca(SETTINGS, c.read_json(src_settings)),
                           strip_orca(SETTINGS, merged_settings(repo, overlay)), IGNORE_KEYS):
            raise SyncError(f"已中止，未收回任何檔案。{src.name} settings.json 與 repo 合併結果不同：{src_settings}\n"
                            f"請手動編輯 {SETTINGS} 或 {overlay}。")
        skip = (SETTINGS,)
    # 先讀完所有來源、算好內容，再一次寫入
    writes = []
    for name, rel in FILE_MAP.items():
        if name in skip:
            continue
        frm, to = src.root / rel, repo / name
        if name == SETTINGS:
            have, mine = strip_orca(name, c.read_json(frm)), c.read_json(to)
            data = None if c.json_same(have, mine, IGNORE_KEYS) else c.to_json_bytes(c.join_ignored(have, mine, mine, IGNORE_KEYS))
        elif name == KEYBINDINGS:
            have, orca = split_orca(name, c.read_json(frm))
            if not orca:
                data = c.read_bytes(frm)
            else:
                data = None if to.exists() and c.json_same(have, c.read_json(to)) else c.to_json_bytes(have)
        else:
            data = c.read_bytes(frm)
        writes.append((frm, to, data))
    for frm, to, data in writes:
        if data is None:
            print(f"[same] {to}")
            continue
        c.write_bytes(to, data)
        print(f"{frm} -> {to}")


def sync(argv, repo, prog="sync_claude.py") -> None:
    ctx = c.build_context(argv, prog)
    if ctx.pull:
        return pull(ctx, repo)
    readonly = c.is_readonly(ctx.args)
    plan = c.target_error_items(ctx.targets)
    plan += [c.readonly_item(readonly, t.root / FILE_MAP[name], "json" if name.endswith(".json") else "text",
                             lambda name=name, t=t: new_plan_item(repo, name, t))
             for name in FILE_MAP for t in ctx.targets if not t.error]
    if readonly:
        return c.report_check(plan, ctx.args.check_verbose)
    c.report_plan_and_stop(plan, ctx.args.force)
    c.apply_plan(plan)


def main(argv=None, repo=None) -> int:
    return c.run_main(sync, argv, repo)


if __name__ == "__main__":
    raise SystemExit(main())
