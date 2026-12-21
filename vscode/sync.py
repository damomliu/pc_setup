"""在 repo 的 vscode/config/ 與 Windows／macOS 的 VS Code 使用者目錄之間同步設定。

用法：
    (Windows) python vscode/sync.py [選項]
    (Mac) python3 vscode/sync.py [選項]

選項：
    預設              repo -> VS Code（settings.json、keybindings.json、mcp.json）。
                      VS Code 執行中也可以跑，會自動重載。
    --pull            VS Code -> repo，在 VS Code UI 改過設定後用來收回 repo。
    --check           唯讀。比對設定檔（same / differ / missing）與各 profile 的 extension
                      （與 extensions.json 比對；缺少或多出都算差異）。有差異 exit 1。
                      JSON 依語意比對，忽略 key 順序、註解與格式。
    --check-verbose   隱含 --check；另印出差異檔案的 unified diff，以及各 profile 缺少／多出的 extension。
    --extensions      依 extensions.json 補裝各 profile 缺少的 extension。
    --prune           搭配 --extensions，另外移除 extensions.json 沒列的 extension。
    --sshfs           依 `tailscale status` 與 ssh/config/ipc.conf 重新產生 config/sshfs.json（只寫 repo）。

config/sshfs.json 存在時，push 會把它的 configs 合併進本機 settings.json 的 sshfs.configs，
--check 比對合併後的結果，--pull 則丟掉 sshfs.configs（該 key 只由 --sshfs 產生）。

macOS 使用 keybindings.macos.json，Windows 使用 keybindings.json；本機檔名皆為 keybindings.json。
只有 --check、--check-verbose、--extensions 需要 VS Code CLI。

--check / --check-verbose 不能與 --pull、--extensions 並用；--prune 必須搭配 --extensions；--sshfs 不能與其他選項並用。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import difflib
import fnmatch
import json
import os
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
CONFIG = REPO / "config"
USER: Path
CODE: Path | None = None
FILES: tuple[tuple[str, str], ...]

IPC_CONF = REPO.parent / "ssh" / "config" / "ipc.conf"
SSHFS_FILE = "sshfs.json"
SSHFS_KEY = "sshfs.configs"
# u14p* 一律用 ipc.conf 的 uigc-14p* alias 連線，不直接列出。
SSHFS_EXCLUDE = ("u14p*",)
# 每台 IPC 共用的欄位；SSHFS extension 不讀 ~/.ssh/config，privateKeyPath 只展開 $VAR、不認 ~。
SSHFS_BASE = {
    "username": "tkk",
    "privateKeyPath": "$USERPROFILE/.ssh/id_ed25519",
    "root": "/opt/aiont-vibration-monitoring",
}


def configure_platform() -> None:
    """依平台選擇使用者目錄與 repo 檔名；不支援的平台在寫入前拒絕。"""
    global USER, FILES
    if sys.platform == "win32":
        USER = Path(os.environ.get("APPDATA", "")) / "Code" / "User"
        keybindings = "keybindings.json"
    elif sys.platform == "darwin":
        USER = Path.home() / "Library" / "Application Support" / "Code" / "User"
        keybindings = "keybindings.macos.json"
    else:
        raise RuntimeError(f"不支援的平台: {sys.platform}（僅支援 Windows 與 macOS）")
    FILES = (("settings.json", "settings.json"), (keybindings, "keybindings.json"), ("mcp.json", "mcp.json"))


def find_code() -> Path:
    """僅 extension 操作需要 CLI；macOS 優先使用應用程式內附的 code。"""
    if sys.platform == "win32":
        candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Microsoft VS Code" / "bin" / "code.cmd"]
    elif sys.platform == "darwin":
        app_cli = Path("Visual Studio Code.app/Contents/Resources/app/bin/code")
        candidates = [Path("/Applications") / app_cli, Path.home() / "Applications" / app_cli]
    else:
        raise RuntimeError(f"不支援的平台: {sys.platform}")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    if sys.platform == "darwin":
        code = shutil.which("code")
        if code:
            return Path(code)
    raise RuntimeError("找不到 VS Code CLI；請安裝 VS Code，或在 macOS 將 code 加入 PATH")


def configure_stdio() -> None:
    """stdout／stderr 設為 UTF-8，避免非 UTF-8 的 Windows terminal 無法輸出繁體中文與箭頭。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="同步 repo 的 vscode/config/ 與 VS Code 使用者設定。", allow_abbrev=False
    )
    parser.add_argument("--pull", action="store_true", help="VS Code -> repo")
    parser.add_argument("--check", action="store_true", help="唯讀比對設定檔與 extension")
    parser.add_argument("--check-verbose", action="store_true", help="--check 並列出 diff 與 extension 明細")
    parser.add_argument("--extensions", action="store_true", help="補裝缺少的 extension")
    parser.add_argument("--prune", action="store_true", help="搭配 --extensions，移除清單外的 extension")
    parser.add_argument("--sshfs", action="store_true", help="重新產生 config/sshfs.json")
    args = parser.parse_args(argv)
    if args.sshfs and (args.pull or args.check or args.check_verbose or args.extensions or args.prune):
        parser.error("--sshfs 不能與其他選項並用")
    checking = args.check or args.check_verbose
    if checking and (args.pull or args.extensions):
        parser.error("--check / --check-verbose 不能與 --pull、--extensions 並用")
    if args.prune and not args.extensions:
        parser.error("--prune 必須搭配 --extensions")
    args.check = checking
    return args


def profile_args(name: str) -> list[str]:
    """Default profile 不帶 --profile。"""
    return [] if name == "Default" else ["--profile", name]


def run_code(*args: str) -> str:
    """執行 VS Code CLI 並回傳 stdout；失敗時丟出 RuntimeError。"""
    proc = subprocess.run(
        [str(CODE if CODE is not None else find_code()), *args], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise RuntimeError(f"code {' '.join(args)} 失敗 (exit {proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def installed_extensions(profile: str) -> list[str]:
    out = run_code(*profile_args(profile), "--list-extensions")
    return [line.strip().lower() for line in out.splitlines() if line.strip()]


def ext_diff(profile: str, wanted: list[str]) -> tuple[list[str], list[str]]:
    """回傳 (missing, extra)：清單有但未安裝、已安裝但清單沒列；id 一律小寫比對。"""
    installed = installed_extensions(profile)
    want = [w.lower() for w in wanted]
    missing = [w for w in want if w not in installed]
    extra = [i for i in installed if i not in want]
    return missing, extra


def load_wanted() -> dict[str, list[str]]:
    return json.loads((CONFIG / "extensions.json").read_text(encoding="utf-8"))


def load_jsonc(path: Path) -> object:
    """讀取 JSONC：剝除字串外的 // 與 /* */ 註解及 trailing comma 後以 json.loads 解析。"""
    return load_jsonc_text(path.read_text(encoding="utf-8-sig"))


def load_jsonc_text(text: str) -> object:
    # 第一段：剝除註解（字串內的 // 不處理）
    out: list[str] = []
    i, n, in_str = 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 1
            out.append(" ")
        else:
            out.append(c)
        i += 1
    # 第二段：剝除 } 或 ] 之前的 trailing comma
    clean = "".join(out)
    res: list[str] = []
    i, n, in_str = 0, len(clean), False
    while i < n:
        c = clean[i]
        if in_str:
            res.append(c)
            if c == "\\" and i + 1 < n:
                res.append(clean[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            res.append(c)
        elif c == ",":
            j = i + 1
            while j < n and clean[j].isspace():
                j += 1
            if j >= n or clean[j] not in "}]":
                res.append(c)
        else:
            res.append(c)
        i += 1
    return json.loads("".join(res))


def parse_ipc_conf(text: str) -> tuple[list[str], dict[str, str]]:
    """回傳 (wildcard pattern, HostName -> alias)；同一 HostName 有多個 alias 時取第一個。"""
    patterns: list[str] = []
    aliases: dict[str, str] = {}
    hosts: list[str] = []
    for line in text.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) < 2:
            continue
        key = parts[0].lower()
        if key == "host":
            hosts = parts[1:]
            patterns += [h.lower() for h in hosts if "*" in h or "?" in h]
        elif key == "hostname":
            for h in hosts:
                if "*" not in h and "?" not in h:
                    aliases.setdefault(parts[1].lower(), h.lower())
    return patterns, aliases


def tailscale_linux_peers(status: dict) -> list[str]:
    """`tailscale status --json` 中 Linux peer 的 MagicDNS 短名稱（含 offline）。"""
    names = []
    for peer in (status.get("Peer") or {}).values():
        if peer.get("OS") != "linux":
            continue
        name = (peer.get("DNSName") or "").split(".", 1)[0] or peer.get("HostName", "")
        if name:
            names.append(name.lower())
    return names


def build_sshfs_configs(peers: list[str], patterns: list[str], aliases: dict[str, str]) -> list[dict]:
    """有 alias 的 peer 用 alias 命名；其餘需符合未排除的 pattern。依 name 排序，name 重複時 alias 優先。"""
    allowed = [p for p in patterns if p not in SSHFS_EXCLUDE]
    found: dict[str, tuple[bool, str]] = {}
    for peer in peers:
        alias = aliases.get(peer)
        if alias:
            found[alias] = (True, peer)
        elif any(fnmatch.fnmatchcase(peer, p) for p in allowed) and not found.get(peer, (False, ""))[0]:
            found[peer] = (False, peer)
    configs = []
    for name in sorted(found):
        group = next((p.rstrip("*?") for p in allowed if fnmatch.fnmatchcase(name, p)), name.split("-", 1)[0])
        configs.append({"name": name, "host": found[name][1], "group": group, **SSHFS_BASE})
    return configs


def find_tailscale() -> str:
    found = shutil.which("tailscale")
    if found:
        return found
    if sys.platform == "win32":
        candidate = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tailscale" / "tailscale.exe"
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError("找不到 tailscale CLI")


def generate_sshfs() -> None:
    proc = subprocess.run(
        [find_tailscale(), "status", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise RuntimeError(f"tailscale status 失敗 (exit {proc.returncode}): {proc.stderr.strip()}")
    patterns, aliases = parse_ipc_conf(IPC_CONF.read_text(encoding="utf-8"))
    configs = build_sshfs_configs(tailscale_linux_peers(json.loads(proc.stdout)), patterns, aliases)
    path = CONFIG / SSHFS_FILE
    path.write_text(json.dumps({"configs": configs}, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    for c in configs:
        print(f"{c['name']:<20} {c['host']}")
    print(f"{len(configs)} hosts -> {path}")


def load_sshfs() -> list[dict] | None:
    """讀取 repo 的 sshfs.json；不存在時回傳 None（settings.json 照原樣同步）。macOS 改用 $HOME。"""
    path = CONFIG / SSHFS_FILE
    if not path.is_file():
        return None
    configs = json.loads(path.read_text(encoding="utf-8"))["configs"]
    if sys.platform == "darwin":
        for c in configs:
            if "privateKeyPath" in c:
                c["privateKeyPath"] = c["privateKeyPath"].replace("$USERPROFILE", "$HOME")
    return configs


def inject_sshfs(text: str, configs: list[dict]) -> str:
    """在 settings.json 文字最後一個 } 前加入 sshfs.configs，保留原本的格式。"""
    data = load_jsonc_text(text) if text.strip() else {}
    if SSHFS_KEY in data:
        raise RuntimeError(f"repo 的 settings.json 不應包含 {SSHFS_KEY}（改由 {SSHFS_FILE} 產生）")
    block = json.dumps(configs, indent=4, ensure_ascii=False).replace("\n", "\n    ")
    body = text.rstrip()
    if not body.endswith("}"):
        raise RuntimeError("settings.json 必須是 JSON object")
    body = body[:-1].rstrip()
    sep = "" if body.endswith("{") else ","
    return f'{body}{sep}\n    "{SSHFS_KEY}": {block}\n}}\n'


def strip_sshfs(text: str) -> str:
    """移除 sshfs.configs；是 push 寫入的尾段時直接切掉以保留格式，否則重新序列化。"""
    data = load_jsonc_text(text)
    if not isinstance(data, dict) or SSHFS_KEY not in data:
        return text
    del data[SSHFS_KEY]
    idx = text.rfind(f'\n    "{SSHFS_KEY}": ')
    if idx >= 0:
        head = text[:idx].rstrip()
        head = head[:-1] if head.endswith(",") else head
        candidate = head + "\n}\n"
        try:
            if json.loads(candidate) == data:
                return candidate
        except json.JSONDecodeError:
            pass
    return json.dumps(data, indent=4, ensure_ascii=False) + "\n"


def normalized(obj: object) -> list[str]:
    """排序 key 後的縮排 JSON 文字，供 diff 使用。"""
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").splitlines(keepends=True)


def check(verbose: bool) -> int:
    diff = 0
    sshfs = load_sshfs()
    for repo_name, user_name in FILES:
        a, b = CONFIG / repo_name, USER / user_name
        ja = jb = None
        if not a.exists() or not b.exists():
            state = "missing"
        else:
            ja, jb = load_jsonc(a), load_jsonc(b)
            if repo_name == "settings.json" and sshfs is not None and isinstance(ja, dict):
                ja[SSHFS_KEY] = sshfs
            state = "differ" if ja != jb else "same"
        if state != "same":
            diff += 1
        print(f"{state:<8} {repo_name}")
        if verbose and state == "differ":
            sys.stdout.writelines(difflib.unified_diff(normalized(ja), normalized(jb), str(a), str(b)))
            print()
    for profile, wanted in load_wanted().items():
        missing, extra = ext_diff(profile, wanted)
        if missing or extra:
            diff += 1
            print(f"[{profile}] missing {len(missing)}, extra {len(extra)}")
            if verbose:
                for i in missing:
                    print(f"  missing {i}")
                for i in extra:
                    print(f"  extra   {i}")
        else:
            print(f"[{profile}] same")
    return 1 if diff else 0


def copy_files(pull: bool) -> None:
    pairs = [
        (USER / user_name, CONFIG / repo_name) if pull else (CONFIG / repo_name, USER / user_name)
        for repo_name, user_name in FILES
    ]
    # 先確認全部來源，避免缺檔時只同步一部分。
    for src, _ in pairs:
        if not src.is_file():
            raise FileNotFoundError(f"找不到來源檔案: {src}")
    sshfs = load_sshfs()
    for src, dst in pairs:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.name == "settings.json" and sshfs is not None:
            text = src.read_text(encoding="utf-8-sig")
            dst.write_text(strip_sshfs(text) if pull else inject_sshfs(text, sshfs), encoding="utf-8", newline="")
            print(f"{src} -> {dst}（{'移除' if pull else '合併'} {SSHFS_KEY}）")
            continue
        shutil.copyfile(src, dst)
        print(f"{src} -> {dst}")


def install_extensions(prune: bool) -> None:
    for profile, wanted in load_wanted().items():
        missing, extra = ext_diff(profile, wanted)
        for i in missing:
            print(f"[{profile}] install {i}")
            run_code(*profile_args(profile), "--install-extension", i)
        if prune:
            for i in extra:
                print(f"[{profile}] uninstall {i}")
                run_code(*profile_args(profile), "--uninstall-extension", i)


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = parse_args(argv)
    global CODE
    try:
        if args.sshfs:
            generate_sshfs()
            return 0
        configure_platform()
        CODE = find_code() if args.check or args.extensions else None
        if args.check:
            return check(args.check_verbose)
        copy_files(args.pull)
        if args.extensions:
            install_extensions(args.prune)
    except (OSError, RuntimeError, json.JSONDecodeError) as e:
        print(f"錯誤: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
