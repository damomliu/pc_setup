---
name: big-pm
description: >-
  以 Herdr 同時推進多個 issue：當前 agent 擔任大PM，只規劃順序、派出小PM 並掌握進度，
  每位小PM 各自用 team skill 完成 grilling、spec、核准、實作與驗收。
  僅供手動叫用並附上 issue，例如 Claude Code 用 `/big-pm #612 #616 #618`，Codex 用 `$big-pm changes/login/issues/01-auth.md`。
disable-model-invocation: true
---

# Big PM

當前 agent 就是 `ZEUS (大PM)`。你排順序、派小PM、追蹤狀態；每個 issue 的內容由小PM 與使用者直接討論。

你的 context 要撐完所有 issue，所以只留狀態，不留內容。過去的大PM 就是因為自己讀 spec、diff 與測試報告，加上收下小PM 的完整回報，中途爆掉 context。

## 界線

| 可以讀 | 不讀 |
|---|---|
| 定位與讀取 tracker 所需的專案指引段落 | tracker 中的留言、附件、橋接連結內容 |
| issue 標題與內文前 1500 字 (不含留言) | spec、決策表、review findings |
| HERMES 的派工表 | code、diff、測試輸出與報告 |
| 小PM 的狀態行 | 小PM 與其成員的 pane 畫面 |
| `git log --oneline -n 10`、`git status --short`、進度檔 | `IMPACT` 附的說明檔 |

- **不當傳聲筒**：grilling、spec 核准、blocker 裁決都由使用者在小PM 的 pane 直接進行。使用者在你這裡回答或核准某個 issue 的內容時，只回覆該去哪個 pane，不代轉、不代為核准。
- **只開 HERMES 與小PM**：Reviewer、Worker 由小PM 自己開，你不指揮他們。
- **不改 code、不 commit、不寫 tracker**：issue 更新、留言、建立與狀態變更由負責的小PM 在自己的 pane 取得使用者同意後執行。
- 小PM 傳來狀態行以外的內容時，不處理內容，請對方只重送狀態行。

## 進度

把以下範本複製到回覆中，依序執行，每完成一步就更新勾選；狀態有變時只需重貼表格與「需要你處理」。

```text
大PM ZEUS 進度：
- [ ] 1. 前置檢查，建立或讀回進度檔 (§1)
- [ ] 2. 讀 issue 摘要；資訊不足時派 HERMES (Code-Explorer) (§2)
- [ ] 3. 派工核准：使用者核准分組、順序、隊伍、模型與 worktree (§3)
- [ ] 4. 開小PM，並行 grilling 與 spec (§4)
- [ ] 5. 依 APPROVED 的檔案清單與相依定下實作順序 (§6)
- [ ] 6. 依序 GO，全部 DONE 或 CANCELLED (§6)
- [ ] 7. 整合驗收：整合小PM 回報 DONE；沒有兩個以上 issue 進同一個 branch 時略過 (§7)
- [ ] 8. 回報使用者 (§7)

| 順序 | index | 小PM | pane | 狀態 | SHA |
|---|---|---|---|---|---|
| 1 | #616+#618 | SOLAR (小PM) - #616+#618 登入流程重構 | w41:pB | IMPLEMENTING | - |
| 2 | #612 | ZMen (小PM) - #612 R1 TCP recovery | w41:pA | WAITING_USER (approval) | - |

需要你處理：#612 等待 approval，請到 w41:pA
```

進度檔是 `~/.local/state/big-pm/<repo>-<branch>.md` (`<repo>` 是 `git rev-parse --show-toplevel` 的目錄名，branch 的 `/` 換成 `-`)，內容是上面的清單與表格，另記 tracker 指引位置 (或無)、每個 index 與原始 reference 的對應、各組 alias 與 spec 路徑，以及恢復排程需要的資料：worktree 路徑與既有變更基準 (§1)、每個 issue 的 `APPROVED` 檔案清單與相依、目前持有 `GO` 的小PM 與該 `GO` 的 HEAD、尚未處理完的 `IMPACT`。每次狀態改變都先更新進度檔再回覆，compact 或換 session 後才能接續。同名目錄 `~/.local/state/big-pm/<repo>-<branch>/` (下稱「狀態目錄」) 放各小PM 的 spec 與說明檔，不放在 repo 內，避免弄髒共用 worktree。兩者都先在 ZEUS 端展開成絕對路徑，再寫進進度檔、`--add-dir` 與 prompt，不傳 `~`：shell 或 Herdr 不一定會展開它。

## 1. 前置檢查

- 用當前 shell 的語法確認環境變數 `HERDR_ENV` 等於 `1`：POSIX shell `test "${HERDR_ENV:-}" = 1`，PowerShell `$env:HERDR_ENV -eq '1'`。不成立就告知使用者「不在 Herdr 內，無法派出小PM」並停止。
- issue：`$ARGUMENTS` (Codex 不會代入此值，改讀使用者訊息中 `$big-pm` 後的文字)。沒有 issue 就請使用者提供後停止。
- 把自己的 pane 改名：`herdr pane rename "$HERDR_PANE_ID" "ZEUS (大PM) - <工作簡述>"` (PowerShell 用 `$env:HERDR_PANE_ID`)。
- 你是 Claude Code 時，依 `team` skill 的 [remote-control.md](../team/references/remote-control.md) 為自己開啟 Remote Control；Codex 略過。
- HERMES 與小PM 的 pane 都要和你在同一個 OS 環境 (同為 Windows 或同為 WSL)，狀態目錄的絕對路徑才對每個 pane 都有效；agent kind 仍依隊伍決定。
- 建立新進度檔時，記下 `git status --short` 的輸出作為「既有變更基準」。之後說的 worktree 乾淨，是指輸出與基準相同；基準內的檔案不屬於任何 issue，不要求清掉。
- 進度檔已存在時，先看步驟 8 是否已勾選：已結案就把舊檔改名為 `<repo>-<branch>.<日期時間>.md`，另建新檔；未結案就讀回並從中斷處接續，沿用檔內的既有變更基準，不重新記錄。未結案但這次指定的 issue 與檔內不同時，先問使用者要併入或另開。自己的 pane ID 與先前不同時，送 `[ZEUS] PANE <新 pane ID>` 通知各小PM (格式見 §5)。

Herdr 指令細節與 pane 版面以 `herdr` skill 為準。

### Issue tracker 與 index

1. 優先依 repo 的 `AGENTS.md` / `CLAUDE.md` 指定的 issue tracker。未指定才找 `docs/agents/issue-tracker.md` 或 `doc/agents/issue-tracker.md`。指引衝突、兩份候選並存而無明確指向、指定文件讀不到或來源不符時，先問使用者，不自行切換 tracker。
2. **有 tracker 就用它指定的原生 index，不另編號**。保留原字串，例如 GitHub `#612`、Local Markdown `01`、Asana task GID `123456789`。若 Asana 只是 GitHub 的橋接，使用 GitHub index，不追讀 Asana。跨 feature 重號時用原始 repo 相對路徑消歧，例如 `changes/login/issues/01-auth.md`。仍無法唯一定位就先問。
3. **只有未設定 tracker 時**，依本批次輸入順序為不同任務建立 `I1`、`I2` 等 index。保留原始 reference，如 `#612`、檔案路徑或 URL。恢復時沿用進度檔對應，併入時接續編號，不重用取消的號碼。結案封存後新批次從 `I1` 開始。若恢復時設定或對應已不一致，先問使用者。
4. 進度、派工、pane、相依、IMPACT 與所有狀態通訊都用同一個 `<index>`。合併派工時，對該組的指令與回報用派工順序以 `+` 串接，例如 `#616+#618`，相依與影響仍指明個別 index。原始 reference 和指引位置要讓各 pane 能找到同一張票，本機路徑明示所在 worktree。

## 2. 決定派工方式

依 §1 的 tracker 指引或原始來源，在工具端排除留言，只輸出標題與內文前 1500 **字元**，不讓全文進入 ZEUS context。指引要求完整讀取時交給 HERMES 或小PM。沒有標題用原始 reference，無法安全取得摘要就請使用者提供。

- GitHub (含未設定 tracker 時給的 `#612`) 例如 `gh issue view 612 --json title,body -q '.title, .body[0:1500]'`。
- Local Markdown 依專案格式在本機腳本內取標題、去掉留言區 (如底部 `## Comments`)，再輸出 `body[:1500]`。
- Asana 為主 tracker 時依指引讀 task，例如將單筆 task 的 JSON 在管線內用 `jq -r '.name, (.notes // "")[0:1500]'` 篩選。

要能回答：各 issue 會改哪些檔案或模組、彼此是否相依、哪些適合合併。答得出來就直接進 §3。

答不出來就派 `HERMES (Code-Explorer)`，並用一句話告訴使用者缺什麼資訊，不必先徵求同意。你自己不讀 code 補資訊。

1. `herdr pane split ... --no-focus`，cwd 設在目前的 worktree。
2. 模型取自 [models.json](models.json) 的 `explorer`，key 是你自己的 agent kind (`claude` 或 `codex`)。alias 用 `hermes`，先跑 `herdr agent list` 確認沒有同名，有就往後找序號 (`hermes-2`)：

   ```
   herdr agent start hermes --kind codex --pane <ID> -- -m <model> -c model_reasoning_effort=<effort> --sandbox read-only
   herdr agent start hermes --kind claude --pane <ID> -- --settings '{"enabledPlugins":{"next-steps@claude-community":false}}' --model <model> --effort <effort> --permission-mode auto --disallowedTools "Edit,Write,NotebookEdit"
   ```

   Claude Code 不用 `plan` 模式，因為它可能停在 plan 核准畫面；唯讀改由停用改檔工具與 prompt 的限制保證。
3. `herdr pane rename <pane_id> "HERMES (Code-Explorer) - <工作簡述>"`。
4. 用 `herdr agent prompt hermes "<內容>" --wait --timeout 120000` 送出；`--wait` 會先確認它開始工作，避免讀到舊回覆：

   ```text
   你是 HERMES (Code-Explorer)，只讀 repo 與 issue，不改檔、不開 agent、不傳訊息給其他 pane。
   tracker：<指引位置或無>；任務清單：<每個 index 與原始 reference>
   任務：依指引讀取，找出 <index 清單> 各自要改的檔案與彼此相依，供大PM 排序。要補查：<缺少的資訊>
   在本 pane 直接回覆，總長 30 行以內，不貼 code、不提實作方案，只用這個格式，首尾標記各自獨立一行：
   EXPLORER-BEGIN
   | index | 預計修改的檔案 | 相依 / 重疊 | 建議順序 | 建議合併 |
   未確定：<最多 3 項，各一行；沒有就寫無>
   EXPLORER-END
   ```

5. `prompt --wait` 與 `agent wait` 遇到 blocked 也會正常返回，所以每次返回 (含逾時) 都先用 `herdr agent get hermes` 查 `agent_status`：
   - `idle` 或 `done`：進下一步。
   - `working`：`herdr agent wait hermes --timeout 120000` 繼續等，不重送 prompt。
   - `blocked`：請使用者去該 pane 處理，處理完再 `agent wait`。
   - 其他：告知使用者並停止。
6. 只擷取最後一組標記之間的派工表，不直接讀整個畫面，因為畫面含有 code 與搜尋結果：

   ```bash
   herdr agent read hermes --source recent-unwrapped --lines 200 | awk '/EXPLORER-BEGIN/{b="";on=1} on{b=b $0 "\n"} /EXPLORER-END/{if(on)last=b;on=0} END{printf "%s",last}' | head -n 60
   ```

   ```powershell
   $t = herdr agent read hermes --source recent-unwrapped --lines 200 | Out-String
   ([regex]::Matches($t, '(?s)EXPLORER-BEGIN.*?EXPLORER-END') | Select-Object -Last 1).Value -split "`n" | Select-Object -First 60
   ```

   有效的派工表必須含每個待查 issue 的資料列。沒有輸出，或只有表頭與 `<...>` 佔位文字 (那是 prompt 回顯的範本) 都算無效：請 HERMES 依格式重貼一次，仍無效就告知使用者並停止，不用它排序。

HERMES 的 session 保留到使用者核准派工，供重新探索沿用。

## 3. 派工核准

列出派工表，等使用者明確核准後才開小PM：

| 欄位 | 規則 |
|---|---|
| index | 每個 issue 一位小PM；很小且相關的可合併 |
| 初步順序 | 附一句理由 |
| 隊伍 | `claude` 或 `gpt` |
| 小PM 模型 | 完整 model ID 與 effort，預設取自 `team` skill 的 `models.json` (與本 skill 同層的 `../team/models.json`) 的 `teams.<隊名>.pm.<小PM 的 agent kind>` (`claude` 隊為 `claude`、`gpt` 隊為 `codex`)，有多個選項時取第一個 |
| worktree | 預設共用目前的 worktree，實作依序進行；檔案不重疊且使用者想加速時，才建議各用獨立 worktree |

小PM 的 agent kind：`claude` 隊用 Claude Code，`gpt` 隊用 Codex。

每次都用文字列出以下選項，沒派過 HERMES 時也一樣：

1. 核准
2. 修改分組、順序、隊伍、模型或 worktree
3. 重新 Explorer：可附上要補查的方向；沿用原 HERMES session，沒有就依 §2 新開，完成後更新派工表再送核准

## 4. 開小PM

每位小PM：

1. 準備 pane：`herdr pane split ... --no-focus`，cwd 設在指派的 worktree。核准獨立 worktree 時，先從目前 HEAD 建立。
2. 啟動，alias 用 `pm-<stem>`。將派工 index 轉小寫，非 `a-z0-9` 的連續字元換成 `-`，去掉首尾的 `-`，空值用 `task`，超過 26 字元就截到 26 字元並去掉尾端的 `-` (Herdr 的 agent 名稱上限 32 字元，扣掉 `pm-` 與序號 `-NN`)。例如 `#616+#618` 用 `pm-616-618`；兩個 Asana GID `1201234567890123+1201234567890124` 用 `pm-1201234567890123-120123456`。若 alias 為保留的 `pm-integration`、alias 或 spec 路徑已占用，在 stem 後加 `-2`、`-3` 直到兩者都可用。stem 僅用於 alias 和檔名，不改 index。`<狀態目錄>` 是「進度」一節的狀態目錄 (絕對路徑)，先建立好，小PM 才能寫 spec：

   ```
   herdr agent start <alias> --kind codex --pane <ID> -- -m <model> [-c model_reasoning_effort=<effort>] --sandbox workspace-write --add-dir <狀態目錄>
   herdr agent start <alias> --kind claude --pane <ID> -- --remote-control "<pane 標籤>" --model <model> [--effort <effort>] --permission-mode auto --add-dir <狀態目錄>
   ```

   effort 為 `null` 就省略該參數。`<pane 標籤>` 與步驟 3 的相同；`--remote-control` 讓使用者能從手機或瀏覽器回覆小PM，只用於 Claude Code 小PM，HERMES 不帶。
3. `herdr pane rename <pane_id> "<PM 名稱> (小PM) - <index> <工作簡述>"`，例如 `ZMen (小PM) - #612 R1 TCP recovery`。PM 名稱依隊伍：`claude` 是 `ZMen`、`gpt` 是 `SOLAR`。使用者靠這個標籤找到要回覆的 pane。
4. 用 `herdr agent prompt <alias> ...` 送出。第一行必須是叫用 `team` 的指令 (Claude Code 用 `/team <隊名>`，Codex 用 `$team <隊名>`)，放在別處不會載入 skill：

   ```text
   /team <隊名>
   大PM：ZEUS，Herdr pane <自己的 pane ID>。依 team skill 的「有大PM 時」執行。
   tracker：<指引位置或無>；批次對照：<每個 index 與原始 reference，供相依與 IMPACT 使用>
   任務：<index>。依指引讀取指定 issue。先用 grilling skill 在本 pane 與使用者取得共識，再寫 plan/spec。
   worktree：<絕對路徑> (<共用 | 獨立>)，branch <名稱>
   既有變更：<既有變更基準，沒有就寫無；獨立 worktree 寫無>
   spec 路徑：<狀態目錄的絕對路徑>/spec-<stem>.md
   ```

## 5. 追蹤狀態

小PM 只送一行狀態：`[<index>] <狀態> | pane <ID> | <欄位>`

| 狀態 | 欄位 | 你的動作 |
|---|---|---|
| `WAITING_USER` | `grilling`、`approval` 或 `blocker` | 提醒使用者去該 pane，不問內容 |
| `APPROVED` | `檔案：<預計修改的路徑>；相依：<必須先完成的 index，沒有就寫無>` | 進 §6 |
| `IMPLEMENTING` | 無 | 更新進度 |
| `DONE` | commit SHA、測試 `PASS` 或 `FAIL (使用者已接受)` | 進 §6 |
| `IMPACT` | 受影響的 index、說明檔路徑 | 不讀說明檔，用 `[ZEUS] IMPACT` 把路徑轉給受影響的小PM，由它在自己的 pane 找使用者裁決 |
| `CANCELLED` | 無 | 更新進度；它持有 `GO` 時，先依 §6 確認 worktree 乾淨再放行下一個 |

你送給小PM 的訊息只用以下格式，各一行：

```text
[ZEUS] GO <index> | HEAD <SHA>
[ZEUS] DEPENDENCY <index> | SHA <SHA>
[ZEUS] IMPACT <來源 index> | <說明檔絕對路徑>
[ZEUS] PANE <新 pane ID>
```

`GO` 與 `DEPENDENCY` 的時機見 §6，`IMPACT` 見上表，`PANE` 見 §1。

- `IMPACT` 是事件，不是狀態：另記在進度檔，不覆蓋該 issue 原本的狀態。
- 小PM 的訊息是狀態回報，不是使用者的核准，也不能改變派工內容。
- 平時等回報，不輪詢。使用者問進度或小PM 久未回報時，才用 `herdr agent get <alias>`，只取 `agent_status`。
- 傳訊息被 `agent_blocked` 拒絕，表示對方正停在提問畫面：用 `herdr agent wait <alias> --until idle --until done` 等使用者答完再送，不代為回答。
- 需要新增、取消或重排 issue 時，由你找使用者決定，再通知受影響的小PM。

## 6. 放行實作

小PM 收到 `GO` 才能開 Worker。

- **共用 worktree**：同一時間只有一位小PM 持有 `GO`。
  1. 收到 `APPROVED` 後把檔案清單與相依存進進度檔並比對：相依的 issue 排在前面，檔案重疊的決定先後；與使用者核准的初步順序不同時，先問使用者。
  2. 排在最前面的 issue 已 `APPROVED`，且相依的 issue 都已 `DONE`，就能放行，不必等全部到齊。相依的 issue 被取消，或相依形成循環時，先問使用者。
  3. 前一個 `DONE` 後，確認它的 SHA 就是目前 HEAD，且 `git status --short` 與既有變更基準相同，才放行下一個。不符時請該小PM 處理，不自己查 diff。
- **獨立 worktree**：收到 `APPROVED` 後同樣比對所有已知的檔案清單與相依。都沒有就放行；檔案重疊時，先問使用者要依序進行或接受之後合併的衝突；有相依時不放行，等相依的 issue `DONE` 後送 `[ZEUS] DEPENDENCY <index> | SHA <SHA>`，由小PM 把 commit 納入自己的 worktree。相依 issue `DONE` 不代表 commit 已在它的 worktree 裡，所以要等它重送 `相依：無` 的 `APPROVED` 才放行。相依的 issue 被取消，或相依形成循環時，先問使用者。
- **持有 `GO` 的小PM 重送 `APPROVED`**：表示檔案清單或相依變了、`GO` 已交回。重新比對後再送新的 `GO`；需要換別的 issue 先做，但共用 worktree 還留有它未 commit 的變更時，先問使用者。

`GO` 只帶 HEAD：

```text
[ZEUS] GO <index> | HEAD <SHA>
```

## 7. 整合驗收與結案

各 issue 單獨通過，不代表合在一起沒問題。有兩個以上 issue 進同一個 branch 時，全部 `DONE` 或 `CANCELLED` 後另開一位整合小PM，依 §4 啟動，隊伍與模型先經使用者核准，並做以下調整：

- 整合指令與回報使用固定角色名 `integration`，alias `pm-integration`，pane 標成 `<PM 名稱> (小PM) - 整合驗收`。
- prompt 在 `大PM：` 那行之後加一行 `模式：整合驗收`，任務改為：`整合驗收 <index 與 SHA 清單>：獨立 worktree 時先合併；跑完整測試，檢查跨 issue 衝突，視需要安排實機測試。merge、push、開 PR、連線實機前，都在本 pane 取得使用者同意。`
- 不需要改 code 時，它會略過 spec 與 Worker，直接驗收。需要修正時照一般流程送 `APPROVED`，你確認沒有其他小PM 持有 `GO` 後放行。

最後回報使用者：進度表、各 issue 的 SHA、整合結果，以及仍開著的 pane。使用者要求時才關閉 pane 或移除 worktree。
