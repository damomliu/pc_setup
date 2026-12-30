# 整合驗收與結案

本檔的 §1、§3、§4、§6 指 [../SKILL.md](../SKILL.md) 的章節。

各 issue 單獨通過，不代表合在一起沒問題。有兩個以上 issue 進同一個 branch 時，全部 `DONE` 或 `CANCELLED` 後另開一位 `HERMES (Integrator)`，由它單獨完成整合驗收：不載入 `team` skill，不開 Reviewer 或 Worker。

1. 從 [models.json](../models.json) 的 `pm.claude` 與 `pm.gpt` 自行選一筆，把選擇與一句理由交給使用者核准，使用者可以改。核准後直接開工，不必再請使用者到該 pane 確認。
2. 依 §1「Pane 位置」在自己的 tab 開新 pane，cwd 設在目標 branch 的 worktree。一律新開 session，不沿用唯讀的 Code-Explorer。alias 用 `hermes-integration`，已有同名就往後找序號 (`hermes-integration-2`)。`<狀態目錄規則>` 與 `agent_not_ready` 的處理同 §4 步驟 2：

   ```
   herdr agent start hermes-integration --kind codex --pane <ID> -- -m <model> [-c model_reasoning_effort=<effort>] --sandbox workspace-write --add-dir <狀態目錄>
   herdr agent start hermes-integration --kind claude --pane <ID> -- --settings '{"enabledPlugins":{"next-steps@claude-community":false},"permissions":{"allow":[<狀態目錄規則>]}}' --model <model> [--effort <effort>] --permission-mode auto
   ```

3. `herdr pane rename <pane_id> "HERMES (Integrator) - 整合驗收"`。
4. 把下方派工檔寫到 `<狀態目錄>/hermes-integration.md`，依 §4 步驟 5 送出。收到 `[integration] IMPLEMENTING` 才算派工成功。

```text
大PM：ZEUS，Herdr pane <自己的 pane ID>
你：HERMES (Integrator)，Herdr pane <Integrator 的 pane ID>
tracker：<指引位置或無>；批次對照：<每個 index 與原始 reference>
worktree：<絕對路徑>，目標 branch <名稱>，HEAD <SHA>
待驗收：<每個 DONE 的 index、SHA、所在 branch 與 spec 絕對路徑>
既有變更：<既有變更基準，沒有就寫無>

任務：單獨完成整合驗收，不載入 team skill，不開其他 agent。
1. 送 `[integration] IMPLEMENTING | pane <Integrator 的 pane ID>`，直接開工。
2. 有 issue 在其他 branch 時先合併，再跑完整測試，檢查跨 issue 衝突，視需要安排實機測試。
3. 測試失敗時，與合併前的結果比對，分清楚是新問題還是原本就有。
4. 全部通過，或使用者已接受失敗項目時，確認變更都已 commit，且 `git status --short` 與「既有變更」相同，再送 `[integration] DONE | pane <Integrator 的 pane ID> | <SHA>，測試 <PASS | FAIL (使用者已接受)>`。

以下動作前，都先送 `[integration] WAITING_USER | pane <Integrator 的 pane ID> | approval`，並在本 pane 取得使用者同意：
- merge、push、開 PR、連線實機、寫入 tracker。
- 改 code，包含解 merge conflict：先說明問題與修正方式，同意後自己修正並 commit，再重跑受影響的測試。
需要改需求或 spec 時不自行修正，送 `[integration] WAITING_USER | pane <Integrator 的 pane ID> | blocker`，在本 pane 說明問題，由使用者決定是否另開小PM。決定另開時：
1. 取得使用者同意後，處理未完成的 merge 與自己未 commit 的變更 (例如 `git merge --abort`)，直到沒有進行中的 merge，且 `git status --short` 與「既有變更」相同。
2. 把問題、相關檔案與使用者的裁決寫到 `<狀態目錄的絕對路徑>/integration-issue-<序號>.md`。
3. 送 `[integration] REQUEST_PM | pane <Integrator 的 pane ID> | <受影響的 index>，<說明檔絕對路徑>`，然後停下來，等大PM 送新的派工檔。
等待結束、繼續工作時，重送步驟 1 的狀態行。使用者取消時送 `[integration] CANCELLED | pane <Integrator 的 pane ID>`。
不修改也不 commit 既有變更。

狀態行用 `herdr agent prompt <大PM pane ID> "<狀態行>"` 送出，只送這一行。被 `agent_blocked` 拒絕時，用 `herdr agent wait <大PM pane ID> --until idle --until done` 等待後再送。
收到 `[ZEUS] PANE <新 pane ID>`：之後的狀態行改送新的 pane。
```

此時沒有小PM 持有 `GO`，Integrator 不需要 `GO`。收到 `[integration] REQUEST_PM` 時：

1. 不讀說明檔。確認 `git status --short` 與既有變更基準相同，不符就請 Integrator 處理。
2. 依 §3 請使用者核准派工，再依 §4 開小PM，index 用回報中受影響的 index，派工檔的「任務」附上說明檔路徑，請小PM 讀取。之後依 §6 放行。
3. 該小PM `DONE` 或 `CANCELLED` 後，用目前的 HEAD 與 SHA 更新 `hermes-integration.md`，依 §4 步驟 5 送給同一位 Integrator 重新驗收。

最後回報使用者：進度表、各 issue 的 SHA、整合結果，以及仍開著的 pane。使用者要求時才關閉 pane 或移除 worktree。
