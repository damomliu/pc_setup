# 開啟 Remote Control

只適用 Claude Code。對象是當前 session (大PM，或沒有大PM 的 PM)，讓使用者離開電腦時也能從手機或瀏覽器回覆。

用當前 shell 執行，`<pane 標籤>` 與 `herdr pane rename` 用的相同，`<pane ID>` 是該指令回傳的 `result.pane.pane_id` (環境變數可能是舊 ID，`agent prompt` 不接受)：

```bash
MSYS_NO_PATHCONV=1 herdr agent prompt "<pane ID>" "/rename <pane 標籤>"
grep -Eq '"bridgeSessionId": *"' "$HOME/.claude/sessions/$CLAUDE_PID.json" || MSYS_NO_PATHCONV=1 herdr agent prompt "<pane ID>" "/remote-control"
```

```powershell
herdr agent prompt "<pane ID>" "/rename <pane 標籤>"
if (-not (Get-Content "$HOME/.claude/sessions/$env:CLAUDE_PID.json" -Raw | ConvertFrom-Json).bridgeSessionId) { herdr agent prompt "<pane ID>" "/remote-control" }
```

- 名稱用 `/rename` 設定，不要寫成 `/remote-control <名稱>`：agent 執行中送出時名稱不會生效，還會變成一則使用者訊息。
- 有 `bridgeSessionId` 表示已連線。此時不再送 `/remote-control`，因為會開啟狀態面板擋住 pane。
- `MSYS_NO_PATHCONV=1` 避免 Git Bash 把開頭的 `/` 轉成 Windows 路徑，其他環境帶著也無妨。
- 送出後再查一次 `bridgeSessionId`。仍沒有時告知使用者一次，請對方看本 pane 是否有確認畫面 (首次使用會出現，由使用者自己選)，或是否未以 claude.ai 帳號登入、被組織停用。不重試，流程照常繼續。
