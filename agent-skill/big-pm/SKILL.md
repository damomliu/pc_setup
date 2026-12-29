---
name: big-pm
description: >-
  以 Herdr 同時推進多個 issue：當前 agent 擔任大PM，只規劃順序、派出小PM 並掌握進度，
  每位小PM 先與使用者 grilling 取得共識，再由使用者叫用 team skill 完成 spec、核准、實作與驗收。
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
| 小PM 的狀態行 | 小PM 與其成員的 pane 畫面 (例外只有 §4 步驟 5、6 的派工檢查) |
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
- [ ] 3. 派工核准：使用者核准 flow chart、分組、梯次、隊伍、模型與 worktree (§3)
- [ ] 4. 依梯次開小PM grilling；每位都回報第一行 WAITING_USER (§4)
- [ ] 5. 依 APPROVED 的檔案清單與相依定下實作順序 (§6)
- [ ] 6. 依序 GO，全部 DONE 或 CANCELLED (§6)
- [ ] 7. 整合驗收：整合小PM 回報 DONE；沒有兩個以上 issue 進同一個 branch 時略過 (§7)
- [ ] 8. 回報使用者 (§7)

| 順序 | 梯次 | index | 小PM | pane | 狀態 | SHA |
|---|---|---|---|---|---|---|
| 1 | I | #616+#618 | SOLAR (小PM) - #616+#618 登入流程重構 | w41:pB | IMPLEMENTING | - |
| 2 | I | #612 | ZMen (小PM) - #612 R1 TCP recovery | w41:pA | WAITING_USER (approval) | - |
| 3 | II | #620 | ZMen (小PM) - #620 連線狀態頁 | - | NOT_OPENED (等梯次 I 全部 APPROVED) | - |

需要你處理：#612 等待 approval，請到 tab "#612 R1 TCP recovery" 的 w41:pA
```

步驟 4 到 6 會重疊：後面梯次還沒開時，前面梯次照常定順序、放行。

進度檔是 `~/.local/state/big-pm/<repo>-<branch>.md` (`<repo>` 是 `git rev-parse --show-toplevel` 的目錄名，branch 的 `/` 換成 `-`)，內容是上面的清單與表格，另記 tracker 指引位置 (或無)、每個 index 與原始 reference 的對應、各組 alias 與 spec 路徑，以及恢復排程需要的資料：已核准的 flow chart、每項的梯次、決策相依、檔案相依與開啟時機 (§3)、worktree 路徑與既有變更基準 (§1)、每個 issue 的 `APPROVED` 檔案清單與相依、目前持有 `GO` 的小PM 與該 `GO` 的 HEAD、尚未處理完的 `IMPACT`。每次狀態改變都先更新進度檔再回覆，compact 或換 session 後才能接續。同名目錄 `~/.local/state/big-pm/<repo>-<branch>/` (下稱「狀態目錄」) 放各小PM 的派工檔、spec 與說明檔，不放在 repo 內，避免弄髒共用 worktree。兩者都先在 ZEUS 端展開成絕對路徑，再寫進進度檔、`--add-dir` 與 prompt，不傳 `~`：shell 或 Herdr 不一定會展開它。

## 1. 前置檢查

- 用當前 shell 的語法確認環境變數 `HERDR_ENV` 等於 `1`：POSIX shell `test "${HERDR_ENV:-}" = 1`，PowerShell `$env:HERDR_ENV -eq '1'`。不成立就告知使用者「不在 Herdr 內，無法派出小PM」並停止。
- issue：`$ARGUMENTS` (Codex 不會代入此值，改讀使用者訊息中 `$big-pm` 後的文字)。沒有 issue 就請使用者提供後停止。
- 把自己的 pane 改名：`herdr pane rename "$HERDR_PANE_ID" "ZEUS (大PM) - <工作簡述>"` (PowerShell 用 `$env:HERDR_PANE_ID`)。**自己的 pane ID 一律用這個指令回傳的 `result.pane.pane_id`**，並寫進進度檔：pane 搬移後環境變數仍是舊 ID，`pane rename` 接受舊 ID，但 `agent prompt` 會回 `agent_not_found`。
- 你是 Claude Code 時，依 `team` skill 的 [remote-control.md](../team/references/remote-control.md) 為自己開啟 Remote Control；Codex 略過。
- HERMES 與小PM 的 pane 都要和你在同一個 OS 環境 (同為 Windows 或同為 WSL)，狀態目錄的絕對路徑才對每個 pane 都有效；agent kind 仍依隊伍決定。
- 建立新進度檔時，記下 `git status --short` 的輸出作為「既有變更基準」。之後說的 worktree 乾淨，是指輸出與基準相同；基準內的檔案不屬於任何 issue，不要求清掉。
- 進度檔已存在時，先看步驟 8 是否已勾選：已結案就把舊檔改名為 `<repo>-<branch>.<日期時間>.md`，另建新檔；未結案就讀回並從中斷處接續，沿用檔內的既有變更基準，不重新記錄。未結案但這次指定的 issue 與檔內不同時，先問使用者要併入或另開。自己的 pane ID 與進度檔不同時，先更新各派工檔的大PM pane，再送 `[ZEUS] PANE <新 pane ID>` 通知各小PM (格式見 §5)。

Herdr 指令細節以 `herdr` skill 為準。

### Pane 位置

- **你的 tab**：HERMES 與每位小PM (含整合小PM) 都開在你目前的 tab，獨立 worktree 也一樣。你在左側，你開的 pane 在你右側由上往下排。先用 `herdr pane layout --pane <自己的 pane ID>` 看版面：tab 內還沒有你開的 pane 時執行 `herdr pane split <自己的 pane ID> --direction right --cwd <目錄> --no-focus`；已有時對其中高度最大的執行 `herdr pane split <該 pane ID> --direction down --cwd <目錄> --no-focus`。不分割使用者原有的 pane，不設數量上限，也不自動開第二個 tab。
- **小PM 的 tab**：小PM 載入 `team` skill 後，會先把自己的 pane 搬到同 workspace 的新 tab 再送 `PLANNING`，Reviewer、Worker 都開在那裡。搬移由小PM 執行，你不代搬。tab 名稱是小PM pane 標籤中 `(小PM) - ` 之後的文字，pane ID 不變。
- `PLANNING` 之後提醒使用者去小PM 的 pane 時，同時寫出 tab 名稱與 pane ID。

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

要能回答：各 issue 會改哪些檔案或模組、彼此有沒有決策相依或檔案相依 (定義見 §3)、哪些適合合併。答得出來就直接進 §3。

答不出來就派 `HERMES (Code-Explorer)`，並用一句話告訴使用者缺什麼資訊，不必先徵求同意。你自己不讀 code 補資訊。

1. 依 §1「Pane 位置」在自己的 tab 開 pane，cwd 設在目前的 worktree。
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
   任務：依指引讀取，找出 <index 清單> 各自要改的檔案與彼此相依，供大PM 排序。決策相依是前置項目的結論改變時，這一項的需求或 spec 會跟著變；檔案相依是改到相同檔案，或需要對方的 commit。要補查：<缺少的資訊>
   在本 pane 直接回覆，總長 30 行以內，不貼 code、不提實作方案，只用這個格式，首尾標記各自獨立一行：
   EXPLORER-BEGIN
   | index | 預計修改的檔案 | 決策相依 | 檔案相依 | 建議順序 | 建議合併 |
   未確定：<最多 3 項，各一行；沒有就寫無>
   EXPLORER-END
   ```

5. `prompt --wait` 與 `agent wait` 遇到 blocked 也會正常返回，所以每次返回 (含逾時) 都先用 `herdr agent get hermes` 查 `agent_status`：
   - `idle` 或 `done`：進下一步。
   - `working`：`herdr agent wait hermes --timeout 120000` 繼續等，不重送 prompt。
   - `blocked`：請使用者去該 pane 處理，處理完再 `agent wait`。
   - 其他：告知使用者並停止。
6. 用 [scripts/explorer_table.py](scripts/explorer_table.py) 只擷取最後一組標記之間的派工表，不直接讀整個畫面，因為畫面含有 code 與搜尋結果。`<skill 目錄>` 是本 SKILL.md 所在目錄的絕對路徑；沒有 `python` 就用 `python3`：

   ```
   python "<skill 目錄>/scripts/explorer_table.py" hermes
   ```

   有效的派工表必須含每個待查 issue 的資料列。exit code 不是 0，或只有表頭與 `<...>` 佔位文字 (那是 prompt 回顯的範本) 都算無效：請 HERMES 依格式重貼一次，仍無效就告知使用者並停止，不用它排序。

HERMES 的 session 保留到使用者核准派工，供重新探索沿用。

## 3. 派工核准

### 相依與梯次

- **決策相依**：前置項目的結論改變時，這一項的需求或 spec 會跟著變。例如要用到前置項目定義的 label 或規則。
- **檔案相依**：改到相同檔案，或需要對方的 commit。

兩種都沒有的項目排在同一梯次，並行開啟；有任一種的，排在所有前置項目之後的梯次。依摘要與 HERMES 結果仍無法確定時，在開啟時機註明「未確定」，由使用者決定。相依形成循環時，指出循環並建議合併成一位小PM，或請使用者指定誰先談。

開啟條件看**整個前一梯次**：

- 預設是前一梯次全部 `APPROVED`，這時才有定案的 spec 可引用。
- 使用者自行指定先後、而該梯次沒有任何相依時，前一梯次全部 `PLANNING` 即可。
- 已進到更後面的狀態也算達成。`CANCELLED` 或 `WAITING_USER (dependency)` 的項目不列入等待；它是待開項目的前置時，前者依 §4 先問使用者，後者仍要等。

使用者可以改梯次，或隨時要求提前開某一項。提前開的項目有決策相依時，提醒一次「共識可能要重談」，之後照使用者的決定做。

### 派工表

列出 flow chart 與派工表，等使用者明確核准後才開小PM。flow chart 用純文字，只寫 index，箭頭表示先後；開啟條件與理由寫在派工表：

```text
I1 ──┬─> I2
     └─> I3
#612
```

| 欄位 | 規則 |
|---|---|
| index | 每個 issue 一位小PM；很小且相關的可合併 |
| 初步順序 | 附一句理由 |
| 梯次 | 用羅馬數字 `I`、`II`、`III`，與 flow chart 一致；順序用 `1`、`2`、`3` |
| 開啟時機 | 條件與理由，例如「立即」、「梯次 I 全部 `APPROVED` 後：決策相依 `I1`，會用到它定義的 label」 |
| 隊伍 | `claude` 或 `gpt` |
| 小PM 模型 | 完整 model ID 與 effort，預設取自 [models.json](models.json) 的 `pm.<隊名>` |
| worktree | 預設共用目前的 worktree，實作依序進行；檔案不重疊且使用者想加速時，才建議各用獨立 worktree |

小PM 的 agent kind 取自同一筆的 `agent`：`claude` 是 Claude Code，`codex` 是 Codex。

每次都用文字列出以下選項，沒派過 HERMES 時也一樣：

1. 核准
2. 修改分組、順序、梯次、隊伍、模型或 worktree
3. 重新 Explorer：可附上要補查的方向；沿用原 HERMES session，沒有就依 §2 新開，完成後更新 flow chart 與派工表再送核准

核准後照 flow 派工：梯次的條件達成就直接開，並告訴使用者開了誰、在哪個 pane。

flow 需要改變時 (新增、取消、重排 issue，或相依有變)，重畫整張 flow chart，另用文字說明改了哪裡，使用者核准後才照新的 flow 走；未受影響的項目照常進行。使用者主動要求的提前開啟，以及小PM 回報的 `dependency` 暫停，使用者都已同意，更新圖並告知即可。

## 4. 開小PM

只開條件已達成的梯次 (§3)，其餘在進度表寫 `NOT_OPENED (<開啟條件>)`，pane 填 `-`。待開項目的前置被取消時，先問使用者要照開、改相依或一併取消。

同梯次的小PM 逐位完成以下步驟，不必等前一位談完：

1. 準備 pane：依 §1「Pane 位置」在自己的 tab 開 pane，cwd 設在指派的 worktree。核准獨立 worktree 時，先從目前 HEAD 建立。
2. 啟動，alias 用 `pm-<stem>`。將派工 index 轉小寫，非 `a-z0-9` 的連續字元換成 `-`，去掉首尾的 `-`，空值用 `task`，超過 26 字元就截到 26 字元並去掉尾端的 `-` (Herdr 的 agent 名稱上限 32 字元，扣掉 `pm-` 與序號 `-NN`)。例如 `#616+#618` 用 `pm-616-618`；兩個 Asana GID `1201234567890123+1201234567890124` 用 `pm-1201234567890123-120123456`。若 alias 為保留的 `pm-integration`、alias 或 spec 路徑已占用，在 stem 後加 `-2`、`-3` 直到兩者都可用。stem 僅用於 alias 和檔名，不改 index。`<狀態目錄>` 是「進度」一節的狀態目錄 (絕對路徑)，先建立好，小PM 才能寫 spec：

   ```
   herdr agent start <alias> --kind codex --pane <ID> -- -m <model> [-c model_reasoning_effort=<effort>] --sandbox workspace-write --add-dir <狀態目錄>
   herdr agent start <alias> --kind claude --pane <ID> -- --remote-control "<pane 標籤>" --model <model> [--effort <effort>] --permission-mode auto --add-dir <狀態目錄>
   ```

   effort 為 `null` 就省略該參數。`<pane 標籤>` 與步驟 3 的相同；`--remote-control` 讓使用者能從手機或瀏覽器回覆小PM，只用於 Claude Code 小PM，HERMES 不帶。

   回 `agent_not_ready` 表示停在啟動畫面，例如新建 worktree 第一次使用時的目錄信任確認：請使用者到該 pane 處理，等 `herdr agent get <alias>` 回 `idle` 再繼續，不代按。
3. `herdr pane rename <pane_id> "<PM 名稱> (小PM) - <index> <工作簡述>"`，例如 `ZMen (小PM) - #612 R1 TCP recovery`。PM 名稱依隊伍：`claude` 是 `ZMen`、`gpt` 是 `SOLAR`。使用者靠這個標籤找到要回覆的 pane。
4. 把下方「派工檔」寫到 `<狀態目錄>/dispatch-<stem>.md`。
5. Claude Code 小PM 先確認沒有停在 `--add-dir` 的目錄信任畫面。此時 `agent_status` 仍是 `idle`，直接送 prompt 會落在選單上，而預設選項是不加入目錄。只輸出符合的行數，不讀畫面內容：

   ```bash
   herdr agent read <alias> --source visible | grep -Fc 'No, start without it'
   ```

   ```powershell
   @(herdr agent read <alias> --source visible | Select-String -SimpleMatch 'No, start without it').Count
   ```

   不是 `0` 就請使用者到該 pane 選 `Yes, add it`，由使用者自己選；使用者說選好後再查一次，為 `0` 才往下。
6. 只送一行：

   ```
   herdr agent prompt <alias> "讀取大PM 派工檔並照做：<派工檔絕對路徑>" --wait --until working --timeout 15000
   ```

   回 `agent_prompt_stalled` 或 `timeout` 時，prompt 可能已送達，先用 `herdr agent get <alias>` 查：`working` 就是已送達；否則用 `herdr agent read <alias> --source visible --lines 15` 只看輸入框。文字還在輸入框就 `herdr agent send-keys <alias> enter`，輸入框是空的才重送一次。仍沒有開始就請使用者去該 pane 查看。

收到該小PM 的第一行 `WAITING_USER` 才算派工成功；在那之前，進度表的狀態寫 `DISPATCHED`，不對使用者說它在等 grilling。

派工檔：

```text
大PM：ZEUS，Herdr pane <自己的 pane ID>
你：<PM 名稱> (小PM)，Herdr pane <小PM 的 pane ID>
隊伍：<隊名>；執行指令：<Claude Code 小PM 寫 /team <隊名>，Codex 小PM 寫 $team <隊名>>
tracker：<指引位置或無>；批次對照：<每個 index 與原始 reference，供相依與 IMPACT 使用>
任務：<index>。依 tracker 指引讀取指定 issue 的完整內容。
worktree：<絕對路徑> (<共用 | 獨立>)，branch <名稱>
既有變更：<既有變更基準，沒有就寫無；獨立 worktree 寫無>
spec 路徑：<狀態目錄的絕對路徑>/spec-<stem>.md
前置 spec：<每個前置 index 與其 spec 絕對路徑，提前開而未核准的註明「未核准」；沒有前置就寫無>

現在只做 grilling：
1. 送 `[<index>] WAITING_USER | pane <小PM 的 pane ID> | grilling`，讀完已核准的前置 spec，再用 grilling skill 在本 pane 與使用者取得共識。
2. 使用者確認共識後，送 `[<index>] WAITING_USER | pane <小PM 的 pane ID> | execution`，列出共識摘要，並請使用者在本 pane 輸入上面的執行指令，或取消這個 issue。
3. 停下來等使用者輸入。執行指令只能由使用者輸入；spec、開成員、改檔都在它載入 team skill 之後，依該 skill 進行。

狀態行用 `herdr agent prompt <大PM pane ID> "<狀態行>"` 送出，只送這一行。被 `agent_blocked` 拒絕時，用 `herdr agent wait <大PM pane ID> --until idle --until done` 等待後再送。
grilling 途中發現需求取決於另一個 issue 尚未定案的結論時，問使用者要繼續談或暫停。選暫停才送 `[<index>] WAITING_USER | pane <小PM 的 pane ID> | dependency <前置 index，多個用逗號分隔>`，然後停下來；收齊這些 index 的 `IMPACT` 後，重送 `grilling` 那一行並繼續談。
使用者取消時送 `[<index>] CANCELLED | pane <小PM 的 pane ID>`。
收到 `[ZEUS] PANE <新 pane ID>`：之後的狀態行改送新的 pane。
收到 `[ZEUS] IMPACT <來源 index> | <說明檔路徑>`：讀說明檔 (可能是前置項目已核准的 spec)，納入 grilling 與使用者討論；已取得共識時，重新確認共識是否仍成立。
```

填寫時把 `<...>` 全部換成實際值。

## 5. 追蹤狀態

小PM 只送一行狀態：`[<index>] <狀態> | pane <ID> | <欄位>`

| 狀態 | 欄位 | 你的動作 |
|---|---|---|
| `WAITING_USER` | `grilling`、`execution`、`approval`、`blocker` 或 `dependency <index>` | 提醒使用者去該 pane，不問內容；`execution` 表示共識已定，請使用者在該 pane 輸入派工檔的執行指令；`dependency` 表示使用者已同意暫停，不必提醒，依下方「等待前置」處理 |
| `PLANNING` | 無 | team skill 已載入，小PM 已搬到自己的 tab，正在寫 spec 與 review (整合小PM 是開始驗收)；更新進度，檢查下一梯次能否開啟 (§3) |
| `APPROVED` | `檔案：<預計修改的路徑>；相依：<必須先完成的 index，沒有就寫無>` | 處理下方「等待前置」，檢查下一梯次能否開啟 (§3)，再進 §6 |
| `IMPLEMENTING` | 無 | 更新進度 |
| `DONE` | commit SHA、測試 `PASS` 或 `FAIL (使用者已接受)` | 進 §6 |
| `IMPACT` | 受影響的 index、說明檔路徑 | 不讀說明檔，用 `[ZEUS] IMPACT` 把路徑轉給受影響的小PM，由它在自己的 pane 找使用者裁決 |
| `CANCELLED` | 無 | 更新進度，檢查下一梯次能否開啟 (§3)；有項目以它為前置時，先問使用者要繼續、改相依或一併取消；它持有 `GO` 時，先依 §6 確認 worktree 乾淨再放行下一個 |

你送給小PM 的訊息只用以下格式，各一行：

```text
[ZEUS] GO <index> | HEAD <SHA>
[ZEUS] DEPENDENCY <index> | SHA <SHA>
[ZEUS] IMPACT <來源 index> | <說明檔絕對路徑>
[ZEUS] PANE <新 pane ID>
```

`GO` 與 `DEPENDENCY` 的時機見 §6，`IMPACT` 見上表與「等待前置」，`PANE` 見 §1。

- **等待前置**：小PM 回報 `dependency`，或在前置核准前提前開啟時，把相依記進進度檔。前置 `APPROVED` 後，送 `[ZEUS] IMPACT <前置 index> | <前置 spec 絕對路徑>` 給它；回報時前置已 `APPROVED` 就立即送。新的相依形成循環時，先問使用者。
- `IMPACT` 是事件，不是狀態：另記在進度檔，不覆蓋該 issue 原本的狀態。
- 小PM 的訊息是狀態回報，不是使用者的核准，也不能改變派工內容。
- 平時等回報，不輪詢。使用者問進度或小PM 久未回報時，才用 `herdr agent get <alias>`，只取 `agent_status`。
- 傳訊息被 `agent_blocked` 拒絕，表示對方正停在提問畫面：用 `herdr agent wait <alias> --until idle --until done` 等使用者答完再送，不代為回答。
- 需要新增、取消或重排 issue 時，由你找使用者決定，依 §3 更新 flow，再通知受影響的小PM。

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
- 派工檔在 `大PM：` 那行之後加一行 `模式：整合驗收`；`前置 spec` 寫無；「現在只做 grilling」的三步改成：送 `[integration] WAITING_USER | pane <小PM 的 pane ID> | execution`，請使用者輸入執行指令，然後停下來等。任務改為：`整合驗收 <index 與 SHA 清單>：獨立 worktree 時先合併；跑完整測試，檢查跨 issue 衝突，視需要安排實機測試。merge、push、開 PR、連線實機前，都在本 pane 取得使用者同意。`
- 不需要改 code 時，它會略過 spec 與 Worker，直接驗收。需要修正時照一般流程送 `APPROVED`，你確認沒有其他小PM 持有 `GO` 後放行。

最後回報使用者：進度表、各 issue 的 SHA、整合結果，以及仍開著的 pane。使用者要求時才關閉 pane 或移除 worktree。
