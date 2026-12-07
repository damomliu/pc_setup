---
name: agent-update
description: 手動在 Windows Herdr 開啟新 pane, 執行 pc_setup 的 update-core.ps1, 等程序結束後以繁體中文總結結果.
---

# Agent Update

1. 載入 `herdr` skill, 確認 `HERDR_ENV=1` 並依安裝版本的 CLI 說明操作. Windows 直接用本機 Herdr. 從 WSL 操作時, 確認 repo 文件 `wezterm/wezterm.md` 所述的 `WIN` profile 可用, 並對每個遠端命令使用 `herdr --machine WIN`. 連不到 Windows Herdr 時回報錯誤.
2. 在 Windows Herdr 開一個新的 sibling pane, 將 cwd 設為 Windows 上的 pc_setup repo 根目錄. 本機用 caller pane, 從 WSL 用查到的 Windows pane ID. 依 pane 尺寸選擇向右或向下分割, 加上 `--no-focus`, 並從回傳 JSON 取新 pane ID. 確認新 pane 已就緒且使用 PowerShell. 從 WSL 操作時, 腳本使用 Windows checkout `C:/Users/user/Documents/pc_setup/agent/update-core.ps1`.
3. 在新 pane 透過 `pane run` 送出下列單行指令一次. 本機依實際 repo 位置填入 Windows 絕對路徑. 預設沿用腳本的更新範圍, 只有使用者指定範圍或 distro 時才加上對應的 `-SkipWin`、`-SkipWsl` 或 `-Distro` 參數, 放在腳本路徑之後.

   ```powershell
   & { $PSNativeCommandUseErrorActionPreference = $false; & pwsh -NoProfile -File 'C:/Users/user/Documents/pc_setup/agent/update-core.ps1'; Write-Output ('AGENT_UPDATE_EXIT' + '=' + $LASTEXITCODE) }
   ```

4. 每次最多等 60 秒, 用 `pane wait-output --regex '^AGENT_UPDATE_EXIT=-?[0-9]+$'` 等待 exit code, 並用 `pane read --source recent-unwrapped` 讀取更新輸出. 逾時就檢查 pane 並繼續等待. 遇到互動提示而需要使用者決定時, 回報提示並等候回覆. 若 pane 結束或無法讀取, 回報已觀察到的輸出及無法確認的部分. 送出或等待出錯時先檢查 pane, 避免重複啟動更新.
5. 用繁體中文回報 Windows / WSL 的成功、失敗、略過項目, 實際顯示的 Claude Code / Codex 版本與腳本 exit code. 有失敗時附上輸出中的原因. 若 plugins 有更新, 提醒重啟 Claude Code session.
