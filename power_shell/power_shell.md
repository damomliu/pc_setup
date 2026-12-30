# PowerShell Profile

本機有兩種 PowerShell，各自讀自己的 profile，內容以 `profile.ps1`（repo 副本）為準，兩邊保持 byte identical。

| | PowerShell 7 | Windows PowerShell 5.1 |
|---|---|---|
| 執行檔 | `pwsh` | `powershell.exe` |
| Profile 路徑 | `~\Documents\PowerShell\Microsoft.PowerShell_profile.ps1` | `~\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1` |

## 內容

- UTF-8
    - 最前面設定 UTF-8（`$utf8`、`[Console]::InputEncoding/OutputEncoding`、`$OutputEncoding`）
    - Cursor / Claude 以管線讀 stdout，預設 OEM 字碼頁 950（Big5），第一次輸出就會鎖死編碼，所以這段必須在最前面，且此前不能輸出任何文字。
- `Set-PSReadLineOption -EditMode Vi -ViModeIndicator Cursor`（須在自訂 KeyHandler 之前，否則會被重設）
- `Ctrl+D`：空行送出 EOF 結束，有字元則刪除游標處字元
- `Import-Module ZLocation`
- WezTerm session 狀態：供「開啟 Herdr Tab」判斷是否關閉未使用的 PowerShell tab
- flutter：把 `C:\src\flutter\bin` 加入 PATH

## Alias

| Alias | 指令 |
|---|---|
| `f` | flutter |
| `cl` | claude |
| `cx` | codex |
| `codex-daemon` | 互動式 PowerShell 直接呼叫原始 Codex CLI, 沿用 CLI 的 daemon 選擇 |
| `ipcweb` | `ssh/ipc-web.ps1`：互動式建立 IPC 設備網頁 SSH tunnel (MCM-204 `1690X`+`6166`、Edge-3 `1700X`) 並開 browser |

## 部署

用 `sync-profile.ps1` 同步：

```powershell
.\power_shell\sync-profile.ps1          # repo -> 兩個 profile
.\power_shell\sync-profile.ps1 -Pull    # PowerShell 7 profile -> repo
.\power_shell\sync-profile.ps1 -Check   # 只比對 SHA256
```

修改時先改 `profile.ps1`，再跑預設同步。現有視窗要重開或執行 `. $PROFILE` 才會生效。

## 互動式 Codex TUI

Windows PowerShell 5.1 和 PowerShell 7 的互動式 ConsoleHost 會將 `~/Documents/pc_setup/power_shell/codex` 加到當前 shell 的 PATH 最前面。兩份 profile 共用 repo 的 [codex.ps1](codex/codex.ps1), 請保留此路徑。Herdr 需要 `codex` 解析為 `ExternalScript` 才能直接啟動。啟動時先解析原始 CLI, `codex-daemon` 直接指向該檔。用 `Get-Command codex,cx,codex-daemon` 確認解析結果。

- `codex`、`cx`、`codex resume <id>` 和 `codex fork <id>` 預設加上 `--no-daemon`。需要共用 daemon 時用 `codex-daemon` 或 `codex-daemon resume <id>`。
- `exec`、`app-server`、`update`、`agents`、`remote-control` 等子命令、`--remote`、`--cloud` 與未知選項原樣轉交。選項依 Codex CLI 0.180.0 整理。更新 CLI 後請核對 `codex --help` 和子命令。
- Herdr 的 `-NoExit -Command` 會載入 wrapper。一般 `-Command`、`-File`、`-NonInteractive`、`-NoProfile` 與直接指定 executable 路徑的呼叫沿用原始 CLI。子程序若繼承 PATH 但沒有 `codex-daemon` alias, wrapper 直接轉交原始 CLI。
- wrapper 透過 script 的 `exit $LASTEXITCODE` 保留退出碼與 `$?`, PowerShell 7 的 `&&`、`||` 也依原始結果執行。兩版 PowerShell 都會消耗裸 `--`, 請用 `codex '--' '--remote'` 將 `--remote` 當 prompt。Windows PowerShell 5.1 的原生參數傳遞可能丟失空字串與內嵌雙引號, 需要精確 JSON 時用 PowerShell 7。

部署前用 `sync-profile.ps1 -Check` 記下三份 SHA256。修改 repo 後確認兩份目的檔仍符合原基準, 再同步並核對三份新 hash 一致。還原時先恢復原始 profile 並同步, 再開新 shell 確認 `codex` 指向原始 CLI。已載入 alias 的舊 shell 可用 `codex-daemon`。

### WSL Ubuntu-24.04

互動式 Bash 由 `~/.bashrc` 載入 `~/.bash_aliases`。若目標不存在, 在 WSL 的 repo 根目錄執行以下指令, 保留 LF 並避免覆寫。若已有其他內容, 先手動檢查再合併。

```bash
bash -n power_shell/codex-interactive.bash
(set -o noclobber; tr -d '\r' < power_shell/codex-interactive.bash > ~/.bash_aliases)
```

新開 Bash 後用 `type -t codex cx codex-daemon` 確認依序為 `function`、`alias`、`function`。透過 `command codex` 使用當下 nvm 的 PATH。非互動 Bash 與 `bash --norc` 沿用原始 CLI。還原時只移除 [codex-interactive.bash](codex-interactive.bash) 的內容, 保留其他編輯, 再開新 shell 驗證。

## 其他

- Windows Terminal settings
- Vim：`Set-PSReadLineOption -EditMode Vi`（見上方內容）
