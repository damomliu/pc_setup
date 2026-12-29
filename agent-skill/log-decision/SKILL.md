---
name: log-decision
description: >-
  執行任務時, 隨手記下 prompt 沒交代而由 agent 自行決定的品味與設計決策, 完成後連同考慮過的其他選項一起列出.
  僅供手動叫用並附上任務, 例如 Claude Code 用 `/log-decision 做一個設定頁`, Codex 用 `$log-decision 做一個設定頁`.
disable-model-invocation: true
---

While implementing this, keep a running list of the taste and design decisions you run into that weren't in my prompt. Output them for me at the end, along with the other options you considered for each one.

- 決定當下就記, 不要完成後才回想.
- 只列真的考慮過的選項, 不湊數.
