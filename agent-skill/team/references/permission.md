# 權限矩陣

## 角色功能

各成員的功能標在團隊檔的名字旁，例如 `ZMen (PM)`。

| 功能 | 職責 |
|---|---|
| PM | 當前 agent；撰寫 plan/spec、開成員、派工、掌握進度、最終驗收 |
| Reviewer | 審 PM 的 plan/spec 與 Worker 的程式，判定 APPROVE-PLAN / APPROVE-IMPLEMENT 或 CHANGES_REQUESTED |
| Worker | 依核准的 plan/spec 或 ticket 實作程式 |

## 矩陣

✅ 可 ・ ❌ 不可 ・ 🔒 須經使用者同意 (每次個別同意，不沿用先前的同意)

| 動作 | PM | Reviewer | Worker |
|---|---|---|---|
| 讀 repo | ✅ | ✅ | ✅ |
| 改 main repo | 僅 plan/spec / tickets | 僅 review / verification | ❌ (簡單的 plan/spec 才可直接改 main repo，但限 plan/spec 或 ticket 允許的檔案) |
| 改 worktree code | ❌ | ❌ | ✅ 僅被指派的 worktree，且限核准的 plan/spec 或 ticket 允許的檔案 |
| 跑 test / lint | ✅ | ✅ | ✅ |
| git commit | 僅文件 | ❌ | ✅ 僅 worktree |
| merge / push / 刪 worktree | 🔒 | ❌ | ❌ |
| `herdr agent` 開新成員 | ✅ | ❌ | ❌ |
| 傳訊息給其他 pane | 全部 | PM | PM |
| 新增 dependency | 🔒 | ❌ | 提給 PM → 🔒 |
| 判定 APPROVE-PLAN / APPROVE-IMPLEMENT / CHANGES_REQUESTED | 最終驗收 | plan/spec 與 code review | ❌ |
| 網路查詢 | ✅ | ✅ | ✅ 僅查文件 |

- 矩陣外的動作一律先問 PM；PM 不確定就問使用者
- 有大PM 時 ([../SKILL.md](../SKILL.md) §6)：
  - 小PM 適用 PM 欄，但只傳訊息給自己的成員與大PM。
  - 小PM 收到 `GO` 後，大PM 指派的 worktree (含多位小PM 共用的) 視為 Worker「被指派的 worktree」，Worker 可在其中改檔與 commit，不受「簡單的 plan/spec」限制。

## 啟動模式

Reviewer 與 Worker 使用相同的 sandbox / permission。唯讀模式會擋掉寫暫存檔的 test，所以不使用；改檔範圍由第一個 prompt 限制。Claude Code 用 `auto`，例行的 Bash 指令也能自動放行，成員不會卡在逐次確認。

| 功能 | Codex | Claude Code |
|---|---|---|
| Reviewer、Worker | `--sandbox workspace-write` | `--permission-mode auto` |

可寫範圍 (本檔的 main repo 指 PM 的 cwd，可能是使用者預先建立的 worktree)：
- Worker：pane cwd 設在被指派的 worktree；獲准直接改 main repo 時 (簡單的 plan/spec) 設在 main repo。
- Reviewer：pane cwd 設在 main repo (可寫 review / verification 檔)。Code review 重用 plan review 的 Reviewer session 還是新建，依 [../SKILL.md](../SKILL.md) §4 步驟 5 的條件。新建且 Worker 在另開的 worktree 時，啟動時要開放每個待審的 worktree，因為 plan review 的 session 沒有這些目錄的權限：
  - Codex：每個 worktree 帶一個 `--add-dir <worktree>`。
  - Claude Code：在 `--settings` 的 `permissions.allow` 為每個 worktree 加一條 `"Read(/<worktree>/**)"`。絕對路徑前要多一個 `/`，例如 `Read(//home/me/repo-wt/**)`、Windows 的 `Read(//c/Users/me/repo-wt/**)`。不用 `--add-dir`，因為目錄沒信任過時會停在確認畫面。
