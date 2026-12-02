"""sync.py、sync_claude.py、sync_codex.py 共用：參數檢查、平台與家目錄解析、JSON／文字差異輸出。"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DISTRO = "Ubuntu-24.04"


class SyncError(Exception):
    """預期內的失敗：顯示訊息後以非零結束，不印 traceback。"""


def configure_stdio() -> None:
    """stdout／stderr 設為 UTF-8，避免非 UTF-8 的 Windows terminal 無法輸出繁體中文與箭頭。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")


def warn(message: str) -> None:
    print(f"警告: {message}", file=sys.stderr)


# ---------------------------------------------------------------------------
# 平台與家目錄
# ---------------------------------------------------------------------------

def detect_platform() -> str:
    """回傳 windows / wsl / macos / linux / other；平台偵測集中在這裡。"""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        if os.environ.get("WSL_DISTRO_NAME") or "microsoft" in platform.release().lower():
            return "wsl"
        return "linux"
    return "other"


def local_home() -> Path:
    return Path.home()


def find_wsl() -> str | None:
    return shutil.which("wsl")


def query_wsl_home(distro: str) -> str:
    exe = find_wsl()
    if not exe:
        raise SyncError("找不到 wsl 命令")
    try:
        result = subprocess.run([exe, "-d", distro, "--", "printenv", "HOME"],
                                capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise SyncError(f"讀不到 WSL ({distro}) 的 HOME") from None
    home = result.stdout.decode("utf-8", errors="replace").strip()
    if result.returncode != 0 or not home:
        raise SyncError(f"讀不到 WSL ({distro}) 的 HOME")
    return home


_wsl_home_cache: dict | None = None  # share_wsl_query() 期間啟用：distro -> HOME 或 SyncError


@contextlib.contextmanager
def share_wsl_query():
    """總入口用：Claude 與 Codex 共用同一次 WSL HOME 查詢結果（含失敗），避免查詢與逾時等待兩次。"""
    global _wsl_home_cache
    _wsl_home_cache = {}
    try:
        yield
    finally:
        _wsl_home_cache = None


def resolve_wsl_home(distro: str) -> str:
    if _wsl_home_cache is None:
        return query_wsl_home(distro)
    if distro not in _wsl_home_cache:
        try:
            _wsl_home_cache[distro] = query_wsl_home(distro)
        except SyncError as e:
            _wsl_home_cache[distro] = e
            raise
        return _wsl_home_cache[distro]
    hit = _wsl_home_cache[distro]
    if isinstance(hit, SyncError):
        raise SyncError(f"{hit}（沿用先前的查詢結果，未重新查詢）")
    return hit


def wsl_unc_root(distro: str, wsl_home: str) -> Path:
    return Path("\\\\wsl.localhost\\" + distro + wsl_home.replace("/", "\\"))


# ---------------------------------------------------------------------------
# 參數
# ---------------------------------------------------------------------------

class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise SyncError(message)


def build_parser(prog: str) -> argparse.ArgumentParser:
    p = _Parser(prog=prog, allow_abbrev=False,
                description="在 repo 的 agent/ 與 Windows、WSL、macOS 之間同步設定與規則。")
    p.add_argument("--pull-win", action="store_true", help="Windows -> repo")
    p.add_argument("--pull-wsl", action="store_true", help="WSL -> repo")
    p.add_argument("--pull-mac", action="store_true", help="macOS -> repo")
    p.add_argument("--check", action="store_true", help="唯讀，只列出每個目標的狀態")
    p.add_argument("--check-verbose", action="store_true", help="唯讀，另列出差異")
    p.add_argument("--force", action="store_true", help="覆蓋內容不同的目標")
    p.add_argument("--distro", default=DEFAULT_DISTRO, help=f"WSL distro（預設 {DEFAULT_DISTRO}；WSL 本機執行時忽略）")
    p.add_argument("--win-only", action="store_true", help="只同步 Windows，不查詢或存取 WSL")
    p.add_argument("--test-win-home", help=argparse.SUPPRESS)
    p.add_argument("--test-wsl-root", help=argparse.SUPPRESS)
    return p


def parse_args(argv, prog: str) -> argparse.Namespace:
    """解析並檢查參數；衝突一律在任何檔案 I/O 與 WSL 呼叫前拒絕。"""
    a = build_parser(prog).parse_args(argv)
    pull = a.pull_win or a.pull_wsl or a.pull_mac
    if a.pull_win + a.pull_wsl + a.pull_mac > 1:
        raise SyncError("--pull-win、--pull-wsl 與 --pull-mac 不能同時使用")
    if (a.check or a.check_verbose) and (pull or a.force):
        raise SyncError("--check / --check-verbose 只能唯讀檢查，不能與 --pull-win / --pull-wsl / --pull-mac / --force 併用")
    if a.win_only and a.pull_wsl:
        raise SyncError("--win-only 不能與 --pull-wsl 併用")
    if (a.test_win_home is None) != (a.test_wsl_root is None):
        raise SyncError("--test-win-home 與 --test-wsl-root 必須成對指定")
    if a.test_win_home is not None and (not a.test_win_home.strip() or not a.test_wsl_root.strip()):
        raise SyncError("--test-win-home 與 --test-wsl-root 不能是空字串")
    return a


@dataclass
class Target:
    name: str  # Windows / WSL / macOS
    root: Path | None
    kind: str  # windows / wsl / macos
    error: str | None = None  # 唯讀檢查時，無法解析家目錄的原因（root 為 None）


@dataclass
class Context:
    args: argparse.Namespace
    targets: list[Target] = field(default_factory=list)  # 推送／檢查的目標
    pull: Target | None = None  # Pull 的來源


def validate_platform(a) -> str:
    """平台與平台相關的參數檢查；不讀寫任何設定、不呼叫 WSL。"""
    plat = detect_platform()
    if plat == "wsl":
        if a.pull_win or a.win_only:
            raise SyncError("WSL 本機執行只同步目前 Linux user，不接受 --pull-win 或 --win-only")
    elif plat == "macos":
        if a.pull_win or a.pull_wsl or a.win_only:
            raise SyncError("macOS 本機執行只同步目前 user，不接受 --pull-win、--pull-wsl 或 --win-only")
        if a.test_win_home is not None:
            raise SyncError("macOS 本機執行不接受 --test-win-home / --test-wsl-root")
    elif plat != "windows":
        raise SyncError(f"尚未支援此平台（{plat}）；目前僅支援 Windows、WSL 與 macOS，未讀寫任何設定")
    if plat in ("windows", "wsl") and a.pull_mac:
        raise SyncError("--pull-mac 只能在 macOS 使用")
    return plat


def build_context(argv, prog: str, preflight=None) -> Context:
    """preflight（例如載入選用依賴）在參數與平台檢查後、任何設定 I/O 與 WSL 呼叫前執行。"""
    a = parse_args(argv, prog)
    plat = validate_platform(a)
    if preflight:
        preflight()
    if plat == "wsl":
        home = Path(a.test_wsl_root) if a.test_wsl_root is not None else local_home()
        t = Target("WSL", home, "wsl")
        return Context(a, [t], t if a.pull_wsl else None)
    if plat == "macos":
        t = Target("macOS", local_home(), "macos")
        return Context(a, [t], t if a.pull_mac else None)

    def win() -> Target:
        return Target("Windows", Path(a.test_win_home) if a.test_win_home is not None else local_home(), "windows")

    def wsl() -> Target:
        if a.test_wsl_root is not None:
            return Target("WSL", Path(a.test_wsl_root), "wsl")
        return Target("WSL", wsl_unc_root(a.distro, resolve_wsl_home(a.distro)), "wsl")

    def wsl_or_error() -> Target:
        """唯讀檢查時 WSL 查詢失敗只標記該目標，其他目標照常檢查；推送仍直接中止。"""
        try:
            return wsl()
        except SyncError as e:
            if not is_readonly(a):
                raise
            return Target("WSL", None, "wsl", str(e))

    if a.pull_win:
        t = win()
        return Context(a, [t], t)
    if a.pull_wsl:
        t = wsl()
        return Context(a, [t], t)
    targets = [win()] if a.win_only else [win(), wsl_or_error()]
    return Context(a, targets)


def is_readonly(a) -> bool:
    return bool(a.check or a.check_verbose)


# ---------------------------------------------------------------------------
# 檔案與 JSON
# ---------------------------------------------------------------------------

def read_bytes(path: Path) -> bytes:
    try:
        return Path(path).read_bytes()
    except OSError as e:
        raise SyncError(f"無法讀取：{path}（{e.strerror}）") from None


def write_bytes(path: Path, data: bytes, mkdir: bool = False) -> None:
    path = Path(path)
    try:
        if mkdir:
            path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError as e:
        raise SyncError(f"無法寫入：{path}（{e.strerror}）") from None


def read_json(path: Path) -> dict:
    """解析失敗時不帶出原始內容，避免診斷訊息洩漏設定值。"""
    try:
        value = json.loads(Path(path).read_bytes().decode("utf-8-sig"))
        if not isinstance(value, dict):
            raise ValueError
        return value
    except Exception:
        raise SyncError(f"無法讀取或解析 JSON：{path}") from None


def canonical(value) -> str:
    """字串比對用的正規化 JSON；true 與 1、1 與 1.0 因此不會被視為相同。"""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def select_managed(obj: dict, ignore) -> dict:
    return {k: v for k, v in obj.items() if k not in ignore}


def json_same(a: dict, b: dict, ignore=()) -> bool:
    return canonical(select_managed(a, ignore)) == canonical(select_managed(b, ignore))


def join_ignored(managed: dict, order: dict, ignored_from: dict, ignore) -> dict:
    """依 order 的 key 順序組出結果：受管 key 取 managed，忽略 key 取 ignored_from（沒有就不放）。"""
    out: dict = {}
    for k in order:
        if k in ignore:
            if k in ignored_from:
                out[k] = ignored_from[k]
        elif k in managed:
            out[k] = managed[k]
    for k in managed:
        if k not in ignore and k not in out:
            out[k] = managed[k]
    for k in ignored_from:
        if k in ignore and k not in out:
            out[k] = ignored_from[k]
    return out


def to_json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# 差異輸出
# ---------------------------------------------------------------------------

_SENSITIVE = re.compile(r"token|secret|password|auth|credential", re.I)
_KEYLIKE = re.compile(r"^(key|api[_-]?key|access[_-]?key|private[_-]?key)$", re.I)


MISSING = "(missing)"  # 該側沒有此項；真實字串值顯示時帶引號，不會與它相同
_ABSENT = object()
_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")


def is_sensitive_path(segments) -> bool:
    """任一路徑段含 token / secret / password / auth / credential、為 key 類名稱，或位於 env 子樹。"""
    for s in segments:
        s = str(s)
        if _SENSITIVE.search(s) or _KEYLIKE.match(s) or s.lower() == "env":
            return True
    return False


def path_label(path) -> str:
    """tuple 路徑轉顯示文字：int 為陣列索引；含 . [ 空白、控制字元等的 key 加引號並跳脫，避免路徑混淆。"""
    out = ""
    for seg in path:
        if isinstance(seg, int):
            out += f"[{seg}]"
            continue
        key = seg if _BARE_KEY.fullmatch(seg) else json.dumps(seg, ensure_ascii=False)
        out += f".{key}" if out else key
    return out


def write_value_diff(path, local: str, want: str) -> None:
    """敏感路徑只遮蔽實際的值，保留 (missing)，才看得出是新增、移除或修改。"""
    if is_sensitive_path(path):
        local, want = (v if v == MISSING else "***" for v in (local, want))
    print(f"  {path_label(path)}: {local} → {want}")


_INLINE_MAX = 60


def _has_sensitive_key(v) -> bool:
    if isinstance(v, dict):
        return any(is_sensitive_path([k]) or _has_sensitive_key(x) for k, x in v.items())
    if isinstance(v, list):
        return any(_has_sensitive_key(x) for x in v)
    return False


def _json_text(v) -> str:
    """單側子樹：短且不含敏感 key 時顯示精簡 JSON，否則只顯示摘要，不展開內容。"""
    if v is _ABSENT:
        return MISSING
    text = json.dumps(v, ensure_ascii=False, separators=(", ", ": "))
    if not isinstance(v, (dict, list)) or not v or (len(text) <= _INLINE_MAX and not _has_sensitive_key(v)):
        return text
    return f"{{{len(v)} 個欄位}}" if isinstance(v, dict) else f"[{len(v)} 個項目]"


def json_changes(local, want, path=()) -> list:
    """遞迴比較：兩側都是 object 或 array 才往下比，其餘（含只存在一側的子樹）列成一筆 (path, 本機, 預期)。"""
    if isinstance(local, dict) and isinstance(want, dict):
        out = []
        for k in list(want) + [k for k in local if k not in want]:
            out += json_changes(local.get(k, _ABSENT), want.get(k, _ABSENT), path + (str(k),))
        return out
    if isinstance(local, list) and isinstance(want, list):
        out = []
        for i in range(max(len(local), len(want))):
            out += json_changes(local[i] if i < len(local) else _ABSENT, want[i] if i < len(want) else _ABSENT, path + (i,))
        return out
    if local is not _ABSENT and want is not _ABSENT and canonical(local) == canonical(want):
        return []
    return [(path, _json_text(local), _json_text(want))]


def line_diff(a: list, b: list) -> list:
    """逐行差異（LCS）：'-' 為本機、'+' 為預期，只列出不同的行。"""
    n, m = len(a), len(b)
    t = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            t[i][j] = t[i + 1][j + 1] + 1 if a[i] == b[j] else max(t[i + 1][j], t[i][j + 1])
    out = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            i += 1
            j += 1
        elif t[i + 1][j] >= t[i][j + 1]:
            out.append(f"- {a[i]}")
            i += 1
        else:
            out.append(f"+ {b[j]}")
            j += 1
    out.extend(f"- {x}" for x in a[i:])
    out.extend(f"+ {x}" for x in b[j:])
    return out


_BOM = b"\xef\xbb\xbf"


def _decode_strict(data: bytes):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def _eol_kind(text: str) -> str:
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf and lf:
        return "混用"
    return "CRLF" if crlf else "LF" if lf else "無換行"


def _trailing_newlines(text: str) -> int:
    return text[len(text.rstrip("\r\n")):].count("\n")


def format_changes(local: bytes, want: bytes, local_text: str, want_text: str) -> list:
    """BOM、換行字元、結尾換行數，只列出兩側不同的項目。"""
    out = []
    bom = ("有" if local.startswith(_BOM) else "無", "有" if want.startswith(_BOM) else "無")
    for label, (a, b) in (("BOM", bom), ("換行字元", (_eol_kind(local_text), _eol_kind(want_text))),
                          ("結尾換行數", (_trailing_newlines(local_text), _trailing_newlines(want_text)))):
        if a != b:
            out.append(f"{label}: 本機 {a} → 預期 {b}")
    return out


def write_text_diff(local: bytes, want: bytes) -> None:
    """逐行差異與格式差異；無效 UTF-8 直接指出是哪一側，不猜測內容。"""
    local_text, want_text = _decode_strict(local), _decode_strict(want)
    bad = [name for name, t in (("本機", local_text), ("預期", want_text)) if t is None]
    if bad:
        print(f"  {'、'.join(bad)}含無效 UTF-8，無法逐行比較")
        return
    lines = line_diff(re.split(r"\r?\n", local_text.rstrip("\r\n")), re.split(r"\r?\n", want_text.rstrip("\r\n")))
    if lines:
        print("  - 本機 / + 預期")
        for line in lines:
            print(f"  {line}")
    fmt = format_changes(local, want, local_text, want_text)
    for line in fmt:
        print(f"  {line}")
    if not lines and not fmt:
        print("  （僅部分行的換行字元不同）")


@dataclass
class PlanItem:
    target: Path | str  # 目標無法解析時為名稱（例如 WSL）
    data: bytes
    kind: str  # json / text / toml
    state: str  # missing / same / differs / update / error
    local: object = None  # json：受管的 dict；text：原始 bytes
    want: object = None
    changes: list = field(default_factory=list)  # toml：[(path, 本機, 預期)]
    note: str = ""  # error 的原因，或唯讀檢查時預知的寫入問題


def readonly_item(readonly: bool, target, kind: str, make) -> PlanItem:
    """唯讀檢查時，單一項目的錯誤（含存取目標時的 OSError）轉為 error 項目，讓其他項目照常檢查；推送時原樣拋出。"""
    try:
        return make()
    except SyncError as e:
        if not readonly:
            raise
        return PlanItem(target, b"", kind, "error", note=str(e))
    except OSError as e:
        if not readonly:
            raise
        return PlanItem(target, b"", kind, "error", note=f"無法存取：{target}（{e.strerror or type(e).__name__}）")


def target_error_items(targets) -> list:
    return [PlanItem(t.name, b"", "", "error", note=t.error) for t in targets if t.error]


def write_plan_overview(plan) -> None:
    for p in plan:
        print(f"{p.state:<8} {p.target}")


def write_plan_details(plan) -> None:
    for p in plan:
        if p.state in ("same", "error"):
            continue
        print(f"== {p.state}: {p.target}")
        if p.note:
            print(f"  注意: {p.note}")
        if p.state == "missing":
            continue
        if p.kind == "text":
            write_text_diff(p.local, p.want)
            continue
        changes = json_changes(p.local, p.want) if p.kind == "json" else p.changes
        if changes:
            print(f"  本機 → 推送預期；{MISSING} 表示該側沒有此項")
        for path, local, want in changes:
            write_value_diff(path, local, want)


def report_check(plan, verbose: bool) -> None:
    """唯讀檢查的輸出；有 error 項目時列出原因並以非零結束（差異本身不算錯誤）。"""
    write_plan_overview(plan)
    if verbose:
        write_plan_details(plan)
    errors = [p for p in plan if p.state == "error"]
    for p in errors:
        print(f"錯誤: {p.note}", file=sys.stderr)
    if errors:
        raise SyncError(f"檢查未完成：{len(errors)} 個項目無法檢查")


def report_plan_and_stop(plan, force: bool) -> None:
    """有 differs 且未 --force 時警告並中止（不寫入任何檔案）。"""
    differs = [p for p in plan if p.state == "differs"]
    if differs and not force:
        for p in differs:
            warn(f"內容與 repo 不同：{p.target}")
        raise SyncError("已中止，未寫入任何檔案。要覆蓋加 --force；要保留本機變更先跑 --pull-win / --pull-wsl / --pull-mac。")


def apply_plan(plan) -> None:
    for p in plan:
        if p.state == "same":
            continue
        write_bytes(p.target, p.data, mkdir=True)
        print(f"[{p.state}] -> {p.target}")
    print(f"已同步；{sum(p.state == 'same' for p in plan)} 個檔案原本就相同。")


def run_main(func, argv, repo) -> int:
    """入口共用的外殼：UTF-8 輸出、預期內錯誤轉為訊息與非零結束。"""
    configure_stdio()
    repo = Path(repo) if repo is not None else Path(__file__).resolve().parent.parent / "config"
    try:
        func(argv, repo)
    except SyncError as e:
        print(f"錯誤: {e}", file=sys.stderr)
        return 1
    return 0
