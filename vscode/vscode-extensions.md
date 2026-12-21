# VS Code Extensions

清單檔：`vscode/config/extensions.json`，用 `python vscode/sync.py --extensions [--prune]` 同步。所有 profile 共用 Default 的 settings，所以 theme 以 `config/settings.json` 的 `workbench.colorTheme`（JetBrains Darcula）為準，沒被選用的 theme／icon theme 不裝。不裝 Docker 相關套件。

`-Prune` 會移除清單沒列的 extension，所以 extension pack 與相依會一起帶進來的成員（例如 `ms-python.python` → `debugpy`、`vscode-pylance`、`vscode-python-envs`）也要列出來。

## Common

所有 profile 都裝。

| extension | 用途 |
|---|---|
| `anthropic.claude-code` | Claude Code（Ctrl+L、Ctrl+Alt+I／K） |
| `openai.chatgpt` | Codex（Ctrl+Alt+L、Shift+Alt+K） |
| `openai.codex-audio` | Codex 語音（chatgpt 相依） |
| `mhutchie.git-graph` | Git Graph |
| `donjayamanne.githistory` | Git 歷史紀錄 |
| `ms-vscode-remote.remote-ssh` | Remote SSH |
| `ms-vscode-remote.remote-ssh-edit` | Remote SSH 編輯 ssh config（remote-ssh 相依） |
| `ms-vscode-remote.remote-wsl` | WSL |
| `ms-vscode.remote-explorer` | Remote Explorer（remote-ssh pack 成員） |
| `shd101wyy.markdown-preview-enhanced` | Markdown 預覽（`settings.json` 有設定它） |
| `yzhang.markdown-all-in-one` | Markdown 編輯（Alt+B／I／M） |
| `johnpapa.vscode-peacock` | 視窗配色 |
| `iliazeus.vscode-ansi` | ANSI log 上色 |
| `naumovs.color-highlight` | 色碼預覽 |


## Default

新視窗預設值。只放寫文件、看資料需要的套件。Common 之外：

| extension | 用途 |
|---|---|
| `anan.jetbrains-darcula-theme` | color theme |
| `redhat.vscode-yaml` | YAML |
| `kelvin.vscode-sshfs` | SSHFS，連 4G IPC（見 [SSHFS](#sshfs)） |

## Python

由原 Default 複製，for Python Development。Common 之外：

| extension | 用途 |
|---|---|
| `anan.jetbrains-darcula-theme` | color theme |
| `sirtori.indenticator` | 縮排範圍提示 |
| `shardulm94.trailing-spaces` | 行尾空白 |
| `janisdd.vscode-edit-csv` | CSV 表格編輯 |
| `ms-python.python` | Python |
| `charliermarsh.ruff` | Python lint、format 與 import 排序 |
| `ms-python.vscode-pylance` | Pylance（python 相依） |
| `ms-python.debugpy` | Python debugger（python 相依） |
| `ms-python.vscode-python-envs` | Python 環境（python 相依） |

## .NET

for .Net(C#) Development。Common 之外：

| extension | 用途 |
|---|---|
| `anan.jetbrains-darcula-theme` | color theme |
| `ms-dotnettools.csharp` | C# |
| `ms-dotnettools.vscode-dotnet-runtime` | .NET runtime（csharp 相依） |
| `patcx.vscode-nuget-gallery` | NuGet |
| `dotjoshjohnson.xml` | XML（csproj、xaml） |

## Flutter

For Flutter Development。用 Catppuccin，不用 Darcula。Common 之外：

| extension | 用途 |
|---|---|
| `catppuccin.catppuccin-vsc` | color theme |
| `catppuccin.catppuccin-vsc-icons` | icon theme |
| `dart-code.dart-code` | Dart |
| `dart-code.flutter` | Flutter |
| `jeroen-meijer.pubspec-assist` | pubspec 加套件 |
| `usernamehw.errorlens` | 行內顯示錯誤 |

settings 是所有 profile 共用的，所以 theme 寫在 idt-siteeye workspace 的 `.vscode/settings.json`：

```json
"workbench.colorTheme": "Catppuccin Mocha",
"workbench.iconTheme": "catppuccin-mocha"
```

## SSHFS

4G IPC 改用 `kelvin.vscode-sshfs`，不用 Remote-SSH：Remote-SSH 每次 VS Code 更新都要在遠端重新下載 VS Code server，連線時 extension host 與 watcher 也持續吃流量，而 IPC 有 4G 流量上限。LAN / Tailscale 上的 `nb`、`pc`、`ollama` 等主機與 WSL 仍用 Remote-SSH / Remote-WSL。只裝在 Default profile。

**連線設定**：SSHFS extension 不讀 `~/.ssh/config`，連線清單 `sshfs.configs` 由 `sync.py` 產生，不要在 SSHFS UI 手動改（下次 push 會覆蓋，`--pull` 也會丟掉）。

```bash
python3 vscode/sync.py --sshfs   # 依 tailscale status 與 ssh/config/ipc.conf 重新產生 vscode/config/sshfs.json
python3 vscode/sync.py           # push 時把 sshfs.json 合併進本機 settings.json 的 sshfs.configs
```

- 主機：`tailscale status` 的 Linux peer（含 offline），符合 `ipc.conf` 的 wildcard pattern；`u14p*` 排除。peer 是 `ipc.conf` 明確 alias 的 `HostName` 時以 alias 命名（例如 `uigc-14p4a` -> `u14p4a-2611`）。
- 共用欄位（`sync.py` 的 `SSHFS_BASE`）：`username: tkk`、`privateKeyPath: $USERPROFILE/.ssh/id_ed25519`（只展開 `$VAR`，不認 `~`；macOS 同步時改為 `$HOME`）、`root: /opt/aiont-vibration-monitoring`。`group` 依 pattern 前綴分組。
- 開啟：SSHFS 側欄選主機 -> Add as Workspace folder，或 URI `ssh://<name>/<絕對路徑>`。其他目錄（`/etc`、log）用 URI 臨時開。

**限制**

- 遠端變動不會自動刷新（extension 的 file watch 未實作，也因此沒有輪詢流量）。remote terminal 跑過 `git pull` 或檔案被 service 改寫後，explorer 按 Refresh、已開檔案用 `File: Revert File`。存檔前 VS Code 會比對 mtime/size，遠端較新時跳衝突對話框，不會靜默覆蓋（mtime 精度為秒）。
- 原生 Source Control 與 Git Graph 只處理 `file://`，在 `ssh://` workspace 找不到 repo，不會產生流量。git 操作改用 remote terminal（workspace folder 右鍵 Open remote SSH terminal，起點為 `root`），執行遠端的 `ggt`。
- 沒有 Pylance、全文搜尋等需要本機檔案的功能；正式開發在本機或 WSL 的 repo 做。
