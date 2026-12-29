---
name: team
description: >-
  以 Herdr 組建並指揮多 agent 開發團隊 (claude、gpt 兩套編制)，由當前 agent 擔任 PM，
  負責撰寫 plan/spec、安排 Reviewer 審查、通過使用者的 Approval Gate 後再開 Worker 派工。
  僅供手動叫用並附上隊名，例如 Claude Code 用 `/team claude`，Codex 用 `$team gpt`。
disable-model-invocation: true
---

# Team

當前 agent 就是 PM。依指定的團隊編制，用 Herdr 開成員、審 plan/spec、派工並掌握進度。

## 進度清單

把以下清單複製到回覆中，每完成一步就更新勾選狀態。依序勾選：前一項未勾選，不得進行下一項；第 5 項必須有使用者明確核准的訊息。§1、§2 停止時不需輸出清單。

```text
Team 進度：
- [ ] 1. 前置檢查：HERDR_ENV=1 (§1)
- [ ] 2. 選定團隊，讀完必讀檔案 (§2-§3)
- [ ] 3. 依 Approval Gate 範本撰寫 plan/spec，Review 紀錄於第 4 項後補 (§4 步驟 1)
- [ ] 4. Review loop：VERDICT: APPROVE-PLAN，或第二輪後已取得使用者裁決並寫入 plan/spec (§4 步驟 2)
- [ ] 5. Approval Gate：使用者明確核准 plan/spec；拆 tickets 時，每張 ticket 含範本必要段落且正式 tickets 已核准 (§4 步驟 3-4)
- [ ] 6. 開 Worker 派工，Worker 回報完成；期間的 blocker 已處理，裁決已寫入 Review 紀錄 (§4 步驟 5、§5)
- [ ] 7. Code review：RESULT: APPROVE-IMPLEMENT，或第二輪後已取得使用者裁決 (§4 步驟 5)
- [ ] 8. 最終驗收，回報使用者 (§4 步驟 5)
```

## 1. 前置檢查

用當前 shell 的語法確認環境變數 `HERDR_ENV` 等於 `1`：POSIX shell `test "${HERDR_ENV:-}" = 1`，PowerShell `$env:HERDR_ENV -eq '1'`。不成立就告知使用者「不在 Herdr 內，無法組建團隊」並停止，不開任何成員。

Herdr 指令細節以 `herdr` skill 與 `herdr agent` 輸出為準。

## 2. 選擇團隊

隊名：`$ARGUMENTS`（Codex 不會代入此值，改讀使用者訊息中 `$team` 後的文字）。本 session 先前收過大PM 的派工檔 (`dispatch-<stem>.md`，內含 `大PM：` 開頭的一行) 時，你是小PM，先重讀該檔，再依 §6 執行。

PM 的廠牌由當前 agent 決定：Claude Code 為 Claude，Codex 為 GPT。本 skill 中「Claude / GPT」指廠牌，「Claude Code / Codex」指 agent。

| 隊名 | 說明 | PM=Claude | PM=GPT |
|---|---|---|---|
| `claude` | Claude PM、GPT Reviewer、Claude Worker | 可選 | 不可選 |
| `gpt` | GPT PM、Claude Reviewer、GPT Worker | 不可選 | 可選 |

兩套編制中，審 plan/spec 與審程式的 Reviewer，都與被審的 PM 或 Worker 不同廠牌，因為兩個廠牌的盲點不同，跨廠牌審查比同廠牌自審更容易抓到問題。

隊名缺少、不認得、或對目前 PM 不可選時：列出上表 (標明哪些不可選及原因)，請使用者重選後停止。不要自動替換成其他隊名。

## 3. 必讀檔案

選定團隊後，開任何成員之前讀：

- 團隊編制：[teams/team-claude.md](teams/team-claude.md) 或 [teams/team-gpt.md](teams/team-gpt.md) (只讀選定的那份)
- 成員模型：[models.json](models.json)，模型換版時只改那個檔 (團隊檔只留編制與職責)：
  - `teams.<隊名>.members`：key 是角色名小寫 (同時是 Herdr alias 基底，`shifu-2` 查 `members.shifu`)；`function` 是功能 (同權限矩陣)，`agent` 是 `herdr agent start --kind` 的值，另有 `model`、`effort` (`null` 表示用本機預設，不帶 effort 參數)。
- 權限矩陣：[references/permission.md](references/permission.md) (兩套團隊都適用)
- 決定派哪位成員時：[references/model-guide.md](references/model-guide.md)；需要價格、effort、限制與使用者評價等細節時再讀 [references/model-guide-detail.md](references/model-guide-detail.md)

## 4. 流程

用 `herdr pane rename "$HERDR_PANE_ID" ...` (PowerShell 用 `$env:HERDR_PANE_ID`) 把自己的 pane 標成 `<PM 名稱> (PM) - <工作簡述>`。自己的 pane ID 一律用它回傳的 `result.pane.pane_id`，因為 pane 搬移後環境變數仍是舊 ID，成員用舊 ID 回報會失敗。你是 Claude Code 時，再依 [references/remote-control.md](references/remote-control.md) 為自己開啟 Remote Control (Codex 略過，成員不開)。然後依序執行。**使用者核准前，不開 Worker、不派工、不改 code。**

1. 撰寫 plan/spec。
2. Review loop：開團隊檔指定的 Reviewer 審 plan/spec，要求最後一行回覆 `VERDICT: APPROVE-PLAN` 或 `VERDICT: CHANGES_REQUESTED`。
   - 一輪 = Reviewer 回覆一次 VERDICT，最多兩輪；上限是為了避免無限來回，兩輪還沒收斂的分歧交使用者裁決。
   - 第一輪 `CHANGES_REQUESTED`：修改 plan/spec，再送同一位 Reviewer 審第二輪。
   - 第二輪仍是 `CHANGES_REQUESTED`：不再送審，列出分歧、選項與建議，等使用者裁決；裁決寫進 plan/spec 後進入下一步。
3. 把定版 plan/spec 交給使用者審查 (Approval Gate)。plan/spec 依下方「Approval Gate 範本」，每個段落都要填。
4. 若拆成 tickets：每張 ticket 都要包含範本的「目標」到「超出範圍時」各段，且正式 tickets 經使用者核准後才派工。
5. 開 Worker 派工；依權限矩陣掌握進度，最後做最終驗收。成員之間的交接都經過 PM。
   - Blocker：Worker 回報 blocker 時，PM 先自行查證事實 (讀 code、跑指令)。牽涉 plan 決策時交使用者裁決，把裁決寫進 plan/spec 的 Review 紀錄，再通知 Worker 繼續。
   - Code review 由 PM 發起：Worker 回報完成後，PM 決定用哪個 Reviewer session。
     - 重用 plan review 的 Reviewer：Worker 的 cwd 與 PM 相同、負責 code review 的成員就是 plan Reviewer，且該 session 仍在 (`herdr agent get <alias>` 為 idle 或 done)。Reviewer 保留 plan 的 context，PM 送後續 prompt：任務是 code review，附 Worker 回報的 diff 與驗證證據、ticket 路徑，並帶 `RESULT:` 格式行。
     - 否則新建 Reviewer session (§5)，第一個 prompt 帶 `RESULT:` 格式行。Worker 在另開的 worktree 時，以 `--add-dir <worktree>` 加入；`--add-dir` 只能在啟動時加，既有 session 看不到新的 worktree。code reviewer 與 plan Reviewer 不同人時也要新建。
     - 新建時 alias 依 §5 往後找序號 (例如 `hufa-2`)；重用沿用原 alias。Review 紀錄寫實際 alias，後續輪次才不會送錯 session。
   - Code review 比照 review loop：第一輪 `RESULT: CHANGES_REQUESTED` 時，PM 把問題轉給 Worker，Worker 修正後回報 PM，PM 再送同一位 Reviewer 審第二輪；第二輪仍是 `CHANGES_REQUESTED` 就不再送審，列出問題、選項與建議，等使用者裁決。拆成 tickets 時，每張 ticket 各自計算輪數。

### Approval Gate 範本

```markdown
# <標題>

## 目標
<要解決的問題與預期結果>

## 範圍
- 允許修改：<檔案 / 模組 / worktree>
- 不在範圍：<明確排除的項目>

## 分工
| 功能 | 成員 | 模型 | 負責 |
|---|---|---|---|
| Reviewer | <角色名> | <model/effort> | plan/spec 與 code review |
| Worker | <角色名> | <model/effort> | <模組或 ticket> |

## 驗收條件
- [ ] <可驗證的條件>

## 驗證與回報證據
- 必跑：<test / lint / build 指令>
- 回報：<diff 摘要、指令輸出、截圖等>

## 超出範圍時
<停止並回報 PM 的條件與方式>

## Review 紀錄
- <Reviewer alias> (plan/spec)：<輪數>，`VERDICT: <結果>`
- <Reviewer alias> (code review)：<輪數>，`RESULT: <結果>`
- 未決分歧與使用者裁決 (含實作 blocker)：<無 / 內容>
```

## 5. 建立成員

1. 準備可用的 shell pane：依 `herdr` skill 的版面規則 `herdr pane split ... --no-focus` (你是小PM 時改依 §6 的「pane 位置」)，cwd 依「啟動模式」的可寫範圍。
2. 以 pane ID 啟動 agent。`<alias>` 是 Herdr agent 名稱，須小寫且在執行中的 agents 間唯一：先跑 `herdr agent list`，用角色名的小寫；已有同名就往後找可用序號，例如 `hufa`、`shifu`、`shifu-2`。

   ```
   herdr agent start <alias> --kind codex --pane <ID> -- -m <model> [-c model_reasoning_effort=<effort>] --sandbox <mode> [--add-dir <worktree>]
   herdr agent start <alias> --kind claude --pane <ID> -- --settings '{"enabledPlugins":{"next-steps@claude-community":false}}' --model <model> [--effort <effort>] --permission-mode <mode> [--add-dir <worktree>]
   ```

   - `--kind`、`<model>`、`<effort>` 取自 [models.json](models.json) 的 `teams.<隊名>.members.<alias 基底>`。effort 為 `null` 就省略，使用本機預設；否則 Codex 帶 `-c model_reasoning_effort=<effort>`、Claude Code 帶 `--effort <effort>`。
   - Claude Code 成員一律在 `--` 之後帶上述 `--settings`，停用 `next-steps` plugin；Codex 成員不需要。
   - `--sandbox <mode>`、`--permission-mode <mode>`、pane cwd 與 `--add-dir` 依 [references/permission.md](references/permission.md) 的「啟動模式」。
3. `herdr pane rename <pane_id> "<角色名> (<功能>) - <工作簡述>"`，例如 `HuFa (Reviewer) - review plan/spec`。
4. 用 `herdr agent prompt <alias> ...` 送出第一個 prompt，依下方範本填寫，不要省略任何一行。`<PM pane ID>` 是 §4 取得的自己的 pane ID；小PM 用派工檔「你：」那行的 pane ID。

   ```text
   你是 <角色名> (<功能>)，PM 是 <PM 名稱> (Herdr pane <PM pane ID>)。
   任務：<任務內容；plan/spec 或 ticket 的路徑>
   允許修改：<檔案、模組或 worktree>；其他檔案一律不改。
   權限限制：<該功能在權限矩陣中所有適用的限制：❌、🔒 與附條件的 ✅>
   完成後：用 `herdr agent prompt <PM pane ID> "<回報>"` 回報 PM，附上 <要回報的證據>。
   超出範圍或不確定時：停止並回報 PM，不要自行擴大範圍。
   ```

   依功能再加一行：
   - Reviewer 審 plan/spec：`回報 PM 的最後一行必須是 VERDICT: APPROVE-PLAN 或 VERDICT: CHANGES_REQUESTED。`
   - Reviewer 做 code review：`回報 PM 的最後一行必須是 RESULT: APPROVE-IMPLEMENT 或 RESULT: CHANGES_REQUESTED。`
   - Worker：`完成或遇到 blocker 時只回報 PM；blocker 要說明卡住的事實與已查證的內容。`
   - Claude Code Worker：`改檔用 Edit / Write 工具；指令直接在 pane cwd 執行，檔案路徑以參數帶入，不加 cd 前綴。`

## 6. 有大PM 時

只在 §2 判定你是小PM 時適用。大PM 同時管多個 issue，只追蹤狀態，不看內容；你是該 issue 的完整 PM，照 §1-§5 執行，並套用以下差異。

開始前先依下方「pane 位置」把自己搬到新 tab，再送 `PLANNING` 給大PM。grilling 已在載入本 skill 前完成，直接用先前與使用者確認的共識寫 spec；共識不在 context 時，請使用者確認後再寫。派工檔的「現在只做 grilling」到此結束，改依本 skill 執行。

- **內容留在自己的 pane**：補充問題、Approval Gate、blocker 裁決都直接問使用者，不請大PM 轉達。只有使用者在本 pane 的明確核准才算數。
- **任務識別**：依派工的 tracker 指引和原始 reference 讀取完整 issue。沿用大PM 指定的 `<index>` (如 `#612`、`01`、原始路徑、Asana GID 或無 tracker 時的 `I1`)，合併派工保留整組寫法如 `#616+#618`。整合驗收用角色名 `integration`。只接受對應本組的 `[ZEUS] GO <index> | HEAD <SHA>`。
- **pane 位置**：
  - 搬移：用 `herdr pane get <pane ID>` 比對自己與大PM 的 `tab_id`。相同就執行 `herdr pane move <自己的 pane ID> --new-tab --label "<tab 名稱>" --no-focus`；不同表示已經搬過，不再搬。`<tab 名稱>` 是自己 pane 標籤中 `(小PM) - ` 之後的文字，例如 `#612 R1 TCP recovery`、`整合驗收`。搬移失敗時告知使用者，然後照常繼續。
  - 成員：Reviewer、Worker 都開在你目前所在的 tab。你在左半邊，成員在右半邊由上往下排：第一位用 `herdr pane split <自己的 pane ID> --direction right --cwd <目錄> --no-focus`，之後對高度最大的成員 pane 用 `herdr pane split <該 pane ID> --direction down --cwd <目錄> --no-focus`。
  - 定位一律用 pane ID，不用環境變數 `HERDR_TAB_ID`，因為搬移後它仍是舊值。
- **pane 標籤**：不改名，自己的 pane 維持大PM 設好的 `<PM 名稱> (小PM) - <index> <工作簡述>`，不改成 `(PM)`。成員的標籤在工作簡述前加上 index，例如 `HuFa (Reviewer) - 01 review spec`。
- **Remote Control**：略過 §4 的開啟步驟，大PM 啟動 Claude Code 小PM 時已帶 `--remote-control`。
- **spec**：寫到派工檔指定的路徑，不放在 repo 內。另加一段「呼叫端與讀取端」，列出每個受影響的呼叫端、回傳值或資料格式的讀取端 (檔案與行號)，以及缺值時的行為；並要求 Reviewer 自行搜尋一次，核對有無遺漏。大PM 不會再查這一項。
- **等 `GO` 才開 Worker**：使用者核准後送 `APPROVED`，等大PM 回 `GO`。收到後先確認 `HEAD` 與訊息相同，再核對 spec 是否仍適用；需要改 spec 就重新取得使用者核准。檔案清單與相依都不變時 `GO` 仍有效；任一有變時停止實作、重送 `APPROVED`，等新的 `GO` 才繼續，因為大PM 要重新比對順序。實作途中改 spec 也一樣。
- **獨立 worktree 的相依**：收到 `[ZEUS] DEPENDENCY <index> | SHA <SHA>` 後，確認該 commit 是否已納入自己的 worktree；尚未納入就在本 pane 取得使用者同意後合併。合併有衝突時不自行解決，也不提前開 Worker：保留現場，送 `WAITING_USER | blocker`，由使用者在本 pane 解決衝突或裁決其他做法。核對 spec 仍適用後，重送 `相依：無` 的 `APPROVED`，再等 `GO`；還有其他相依就列出剩下的。
- **IMPACT**：收到 `[ZEUS] IMPACT <來源 index> | <說明檔路徑>` 後讀說明檔，在本 pane 請使用者裁決是否影響自己的 spec。需要改 spec 就重新取得使用者核准；檔案清單或相依有變時，依上方規則重送 `APPROVED`。
- **大PM 換 pane**：收到 `[ZEUS] PANE <新 pane ID>` 後，之後的狀態行都改送新的 pane ID。
- **共用 worktree**：同一時間只有持有 `GO` 的小PM 可以讓 Worker 改檔。持有 `GO` 的小PM 送 `DONE` 或 `CANCELLED` 前，自己的變更要已 commit 或經使用者同意清除，讓 `git status --short` 與派工檔的「既有變更」相同；既有變更不屬於這個 issue，不修改也不 commit。沒有持有 `GO` 就沒有自己的變更，取消時直接送 `CANCELLED`，不必檢查。
- **整合驗收**：派工檔有 `模式：整合驗收` 時，進度清單只做第 1、2、8 項，第 3-7 項標為略過，送 `PLANNING` 後直接驗收並送 `DONE`。發現需要改 code 時，恢復第 3-7 項的一般流程。
- **Issue tracker**：依專案指引更新、留言、建立 issue 或變更狀態，每次寫入前都要在本 pane 取得使用者同意。`DONE` 不自動變更 tracker。repo 內的 tracker 在取得 `GO` 前只把待辦記在外部 spec，持有 `GO` 時才可經同意寫入並納入該次 commit，不碰既有變更基準內的檔案。

用 `herdr agent prompt <大PM pane ID> "<狀態行>"` 回報，只送一行，不附決策、問題內容、review findings 或測試輸出：

```text
[<index>] <狀態> | pane <自己的 pane ID> | <欄位>
```

| 狀態 | 時機 | 欄位 |
|---|---|---|
| `PLANNING` | 本 skill 載入後，開始寫 spec 或整合驗收前 | 無 |
| `WAITING_USER` | 開始等使用者回覆前；同一階段只送一次 | `approval` 或 `blocker` (`grilling`、`execution` 在載入本 skill 前已送過) |
| `APPROVED` | 使用者已核准 spec，或重新核准且檔案清單或相依有變 | `檔案：<預計修改的路徑>；相依：<必須先完成的個別 index，沒有就寫無>` |
| `IMPLEMENTING` | 已開 Worker，或 blocker 解除後繼續 | 無 |
| `DONE` | 最終驗收通過 | commit SHA、測試 `PASS` 或 `FAIL (使用者已接受)` |
| `IMPACT` | 決定會影響其他 issue；細節寫成說明檔，放在 spec 同目錄 | 受影響的個別 index、說明檔路徑 |
| `CANCELLED` | 使用者取消這個 issue | 無 |

回報被 `agent_blocked` 拒絕時，表示大PM 正在等使用者：用 `herdr agent wait <大PM pane ID> --until idle --until done` 等待後再送。
