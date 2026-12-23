# GPT / Claude 模型特性整理（team 派工參考）

模型定位簡表：[model-guide.md](model-guide.md)。

## 目錄

- [1. 總表](#1-總表)
- [2. Claude (Anthropic)](#2-claude-anthropic)
- [3. GPT (OpenAI)](#3-gpt-openai)
- [4. 來源](#4-來源)

查詢日期：2026-12-22。

**來源可信度**

- 規格、價格、effort 與 API 限制依 Anthropic、OpenAI 官方文件核對；官方文件沒有明文的標「未查到」。
- 評測數字皆為廠商自行發布，須連同評測版本與 effort 條件解讀，不同版本不可混比。
- 「評價」欄是使用者的實際使用心得，不是官方評測；`-` 表示尚未填寫。
- 標明「團隊建議」的內容是起始設定，仍需以實際任務驗證。

## 1. 總表

| 家族 | API ID | 定位 | 評價 | 價格 in / out（USD / MTok） | Effort 範圍（API 預設） | Context / Max out |
|---|---|---|---|---|---|---|
| Claude | `claude-fable-5-2` | 最強一級；高難度推理、長程 agent、深度研究 | 使用經驗少 | $8 / $40 | low–max（high） | 1M / 128K |
| Claude | `claude-opus-5-5` | 主力；長時間 agentic coding | - | $4 / $20 | low–max（medium） | 1M / 128K |
| Claude | `claude-sonnet-5-6` | 速度與智力平衡；範圍明確的日常 coding | - | $2 / $10 | low–max（medium） | 1M / 128K |
| Claude | `claude-haiku-5-5` | 最便宜最快；高量、subagent | - | $0.10 / $0.50 起 | low–max（medium） | 1M / 128K |
| GPT | `gpt-6.3-astra` | 旗艦；高難度 coding、visual design、research | 使用經驗少 | $8 / $40 | low–max（medium），無 none | 1.05M / 128K |
| GPT | `gpt-6.1-sol` | 日常主力；複雜 coding / agent | - | $2 / $10 | low–max（medium），無 none | 1.05M / 128K |
| GPT | `gpt-6.1-terra` | 視覺推理、精準 computer use、定界 code fix、自然寫作 | - | $1 / $5 | none–max（medium） | 1.05M / 128K |
| GPT | `gpt-6-luna` | 便宜、高量、明確任務 | - | $0.10 / $0.50 | none–max（medium） | 1.05M / 128K |

**Next-generation**

| 家族 | API ID | 定位 | 評價 | 價格 in / out（USD / MTok） | Effort 範圍（API 預設） | Context / Max out |
|---|---|---|---|---|---|---|
| Claude | `claude-opus-5-6` | Opus 5.5 後繼；官方目前的預設推薦 | - | $4 / $20 | low–max（medium） | 1M / 128K |
| GPT | `gpt-6.2-sol` | 6.1 Sol 後繼；官方目前的日常主力 | 不好用 | $2 / $10 | low–max（未查到；官方建議 medium 起始），無 none | 1.05M / 128K |

**前一版**（不在主表，[../models.json](../models.json) 已不再使用，保留供對照）

| 家族 | API ID | 接替版本 | 價格 in / out（USD / MTok） | Effort 範圍（API 預設） | Context / Max out |
|---|---|---|---|---|---|
| Claude | `claude-sonnet-5-5` | `claude-sonnet-5-6` | $2 / $10 | low–max（high） | 1M / 128K |
| GPT | `gpt-6-astra` | `gpt-6.3-astra` | $10 / $50 | low–max（未查到），無 none | 1.05M / 128K |

REF：價格為 Standard、未快取的 input 與 output 單價；長 context、cache 與速度模式另計。API 預設 effort 與 Claude Code / Codex 的預設設定須分別確認。

補充：

- **選 model 與 effort**：以代表性任務比較不同設定，選擇達到品質要求的最低成本組合。effort 名稱相同但**不等價**，跨廠牌或同系列換版都要重測，不能直接搬設定。
- Claude 皆為 adaptive thinking；除 Haiku 5.5 外，表列 Claude 模型都不能完全關閉 thinking。[來源][claude-overview]
- Claude knowledge cutoff：Opus 5.6、Sonnet 5.6 為 2026-10；其餘為 2026-06。[來源][claude-overview]
- GPT knowledge cutoff：6.3 Astra、Luna 為 2026-05-18；6.2 Sol、Terra 為 2026-06-01；6.1 Sol、6 Astra 為 2026-04-30。[來源][gpt-models]
- GPT 的支援清單均未包含 `minimal`。6.3 Astra 在 Chat Completions 使用 `max` 可能回 400，此時改用 `xhigh`；Responses API 支援 `max`。[來源][gpt-reasoning]
- GPT 長 context 加價適用表列所有 GPT 模型：input（含 cached）超過 272K tokens 時，**整筆 request** 的 input 與 cache rates ×2、output ×1.5。[來源][gpt-pricing]
- GPT tool calling 使用 Responses API；例外是 Luna 可在 Chat Completions 使用 function calling，但僅限 `reasoning_effort: "none"`。[來源][gpt-reasoning]
- 6.3 Astra、6.2 Sol 的 max input 為 922K。Codex 預設 context 比 API 規格小：6.3 Astra 272K、6.2 Sol 500K，可用 `model_context_window` 調到 872K。[來源][codex-models]

## 2. Claude (Anthropic)

Anthropic 2026-12-21 發布的 coding 評測（未註明者為各模型最高 effort）：[來源][claude-56-launch]

| 評測 | Fable 5.2 | Opus 5.6 | Opus 5.5 | Sonnet 5.6 | Sonnet 5.5 |
|---|---|---|---|---|---|
| FrontierCode 2.0 Main | 50.2%（xhigh） | 57.6%（xhigh） | 47.3% | 52.1%（xhigh） | 42.2% |
| Terminal-Bench 4.1 | 68.0% | 73.0% | 69.2% | 67.9% | 68.8% |

### Fable 5.2 — 高難度推理與長程 agent

- **強項**：數小時的長程 agent、多步驟研究、從分析做到完成的文件 / 試算表 / 簡報；適合當 orchestrator 或 advisor。[來源][claude-choosing]
- **官方建議**：先用 Opus；提高 effort 仍不足時才升 Fable。純 coding 不必優先選它。[來源][claude-choosing]
- **effort 建議**：從 `high` 起始，多數能力增益在 high 已出現；`xhigh` 用於已量測到增益的最難任務，`max` 通常只多一點增益。[來源][claude-effort]
- **注意**：[來源][claude-fable-52]
  - 長任務可能未完成就結束回合，列出剩餘事項或提議繼續；low / medium 較常發生。
  - prompt 沒說明 code 歸屬時，傾向在既有結構上追加，發現附近問題只回報不修。派工要寫清楚可修改範圍。
  - 可能大量委派 subagent，占去 session 的大部分成本。
  - 需 30 天資料保留。

### Opus 5.5 — 主力

- **強項**：多小時自主 coding、大型重構、複雜系統工程、code review、需要判斷力的開放式任務。
- **effort 建議**：從 `medium`（預設）起始，困難任務再提高。[來源][claude-effort]
- **注意**：
  - 不支援強制 tool use（`tool_choice: any/tool` 會 400）。
  - tool call 之間的進度文字放在 thinking block，UI 可能看起來「靜默」。
  - 沒有 Opus 5.6 的 30 天資料保留要求。[來源][claude-opus-56]

### Opus 5.6 — next-generation

- **與 5.5 的差異**：同價；讀來源更深入、更常檢查自己的成果，視覺與空間理解明顯提升。官方目前建議多數工作從它開始。[來源][claude-56-launch]
- **成本效益**：FrontierCode 2.0 在 `medium` 為 56%，Opus 5.5 為 31%，且每次執行成本較低。[來源][claude-56-launch]
- **effort 建議**：從 `medium`（預設）起始；同名 effort 的思考量與 5.5 不同，需重測。[來源][claude-effort]
- **注意**：
  - 需 30 天資料保留，符合資格的組織除外。[來源][claude-opus-56]
  - 可能讀取超過任務所需的資料，也可能先呼叫工具才說明計畫。[來源][claude-opus-56]
  - 可能過度謹慎：為小副作用停下請示，或把其他 agent 的提醒當成規則而留下未完成的工作。[來源][claude-opus-56-prompt]
  - 可能花很多時間跑 test、build 與 script。[來源][claude-opus-56-prompt]

### Sonnet 5.6 — 性價比主力

- **官方定位**：範圍明確的 coding、agent 與企業工作，例如修 bug、指定範圍的程式產生、資料分析。[來源][claude-choosing]
- **effort 建議**：從 `medium`（預設）起始；不足時先試 `high`、`xhigh`，最後才用 `max`，因為 max 可能多耗大量 token 卻沒有增益。[來源][claude-effort]
- **與 5.5 的差異**：
  - API 預設 effort 由 `high` 降為 `medium`。[來源][claude-sonnet-56]
  - 做得更徹底，在 Claude Code 預設 effort 下成本約多 10%；`low` 較省，且通常仍優於 5.5。[來源][claude-sonnet-56-prompt]
  - Terminal-Bench 4.1 略低於 5.5（67.9% 比 68.8%），並非每項評測都進步。
- **注意**：[來源][claude-sonnet-56-prompt]
  - 有時會做未要求的修改；派工要限定範圍，驗收要看實際 diff。
  - 回報可能漏掉重要細節；要求列出所有修改、失敗、假設與未測試的項目。
  - 對模糊需求可能較常停下來提問。

### Haiku 5.5 — 便宜快速的 subagent

- **強項**：分類、抽取、routing、摘要、資料查詢等高量或低延遲工作。[來源][claude-overview]
- **effort 建議**：多數工作（含 agentic coding）從 `medium` 起始；較長的 agent 任務與嚴格遵循指令用 `high`。用到 `xhigh` / `max` 時，應同時與 Sonnet 5.6 比較成本與品質。[來源][claude-effort]
- **團隊建議**：只派切得很細的 ticket，每票限單一檔案或單一函式，並附驗收指令。
- **注意**：
  - `low` 在長 agent prompt 下較容易略過搜尋、提早停止或省略檢查。[來源][claude-effort]
  - 複雜 agentic coding 明顯較弱。
  - 資安相關請求擋得比前代嚴（pentest 類會拒絕）。

## 3. GPT (OpenAI)

官方 model-selection 指引的 effort 對應（只涵蓋 6.3 Astra、6.2 Sol、Terra、Luna，**不含 6.1 Sol**）：[來源][gpt-selection]

| 模型 | effort | 對應工作 |
|---|---|---|
| 6.3 Astra | `low` | brief 清楚，遵循既有風格與慣例產出 |
| 6.3 Astra | `medium` | 依 mockup 修改 app，維持既有功能 |
| 6.3 Astra | `xhigh` | 比較矛盾的研究，驗證可能改變決策的假設 |
| 6.2 Sol | `medium` | 在既有 codebase 修 bug / 加功能、供 review 的文件草稿 |
| 6.2 Sol | `xhigh` | 需要多輪測試與修訂的多步驟工作 |
| Terra | `medium` | 操作桌面 app、更新紀錄、可驗證的局部修正 |
| Luna | `low` | 小幅檔案修改、欄位抽取 |
| Luna | `xhigh` | 跨 app 找更新、在明確限制下解題 |

### GPT-6.3 Astra — 旗艦

- **官方定位**：困難的 coding、visual design、研究與專業工作；Codex 建議用於困難的跨服務 bug、複雜 app 與 research。[來源][gpt-astra-63]、[Codex 模型指引][codex-models]
- **成本**：input 與 output 單價為 6.1 Sol 的 4 倍；此比例不代表每個任務的總成本比例。
- **評測**：Terminal-Bench 4.1 為 67.3%、每題 $4.40；官方未註明 effort。[來源][gpt-astra-63-launch]
- **團隊建議**：用於高難度、需求模糊或需要持續判斷的任務。
- **注意**：
  - Respecting Warnings 評測的違規率由 6.2 Astra 的 17.41% 升至 29.28%，退步主要集中在低嚴重度行為；數值不代表日常使用失敗率。Review 時要核對授權範圍。[來源][gpt-astra-63-safety]
  - 不支援 Pro mode 與 Ultrafast mode。[來源][gpt-guide]

### GPT-6.1 Sol — GPT 側日常主力

- **官方定位**：以較低成本提供接近 GPT-6 Astra 的能力，適合複雜 coding、computer use 與專業工作。官方已把日常主力的推薦改為 6.2 Sol，但 6.1 Sol 未公告 API 停用。[來源][gpt-sol-61]、[Deprecations][gpt-deprecations]
- **評測範圍**：官方在 DeepSWE 1.1 報告其表現與 GPT-6 Astra 相當、成本約為五分之一。這是特定評測結果，不能推論所有 coding 任務皆相當。[來源][gpt-sol-61-launch]
- **effort 建議（團隊起始值）**：`medium` 起始，review 或困難任務用 `high`。
- **注意**：
  - 發布時的 Respecting Warnings 評測中，unwanted persistence 為 23.5%，GPT-6 Astra 為 17.4%。後來的版本改了指標定義，不可與 6.2 / 6.3 的數字直接比較。[來源][gpt-sol-61-safety]、[新版指標][gpt-62-safety]
  - Review 時需核對完成證據、實際 diff 與授權範圍。

### GPT-6.2 Sol — next-generation

- **使用者評價**：不好用。官方雖列為日常主力，派工仍優先用 6.1 Sol。
- **官方定位**：日常 coding、寫作與大規模 agent workflows；多數 API workflow 建議從 `medium` 起始。[來源][gpt-sol-62]、[Model selection][gpt-selection]
- **評測**：FrontierCode 2.0 與 6.2 Astra 差距不到 0.5 分、成本約五分之一，兩者皆為 `max`。[來源][gpt-62-launch]
- **注意**：
  - 官方指出某些評測中較容易漏報 blocker，例如檔案不存在或無法使用搜尋；Codex 已加入指令降低漏報。[來源][gpt-62-launch]
  - 修改先前的對話內容或切換某些模型時，可能丟棄 reasoning items，降低品質或增加重做成本。[來源][gpt-guide-62]

### GPT-6.1 Terra — 視覺 / 操作 / 精準局部修改的中階選項

- **官方定位**：快速且高效率的視覺推理、精準 computer use，以及清楚自然的寫作；典型任務包括比對產品圖片、閱讀技術圖面、操作應用程式畫面、撰寫與修訂文字。[Terra 規格][gpt-terra]、[官方介紹][gpt-terra-launch]
- **Coding 適用範圍**：適合需求和驗收條件明確的 scoped code fixes、UI / 畫面問題修正、指定檔案或指定函式修改；大型跨模組架構或複雜長程 coding 優先考慮 Sol / Astra。[Model selection][gpt-selection]
- **事實錯誤評測**：官方內部的誘發錯誤題集在 `low` effort 下，錯誤率由 GPT-5.6 Terra 的 53.6% 降至 16.7%；在 `max` effort 下為 4.3%。該數字不是普遍 hallucination rate。[官方介紹][gpt-terra-launch]
- **工具與限制**：支援 structured outputs、web/file search、computer use、code interpreter、hosted shell、apply patch 等；接受文字與圖片輸入，不支援音訊、影片與 fine-tuning。[Terra 規格][gpt-terra]
- **effort 建議（團隊起始值）**：畫面對照、明確的 UI / XAML fix 或單點 bug 用 `medium`；需要檢查多個狀態或回歸測試用 `high`；提取 / 簡單文案可比較 `low`。只有困難案例再測 `xhigh` / `max`。
- **派工驗收**：提供可重現步驟、輸入截圖或技術圖、受影響檔案、允許修改範圍、測試指令；回報應包含 diff 與實際測試結果。

### GPT-6 Luna — 便宜高量

- **官方定位**：高效率、範圍明確且高量的工作，包括摘要、抽取與 focused coding。[來源][codex-models]
- **effort 建議（團隊起始值）**：coding 用 `high` 起始；抽取、分類等明確任務比較 `low` 或 `medium`，以標註樣本驗證。反覆失敗時改用 Terra。
- **注意**：
  - 是否適合任務應以驗收結果判斷，不能將不同 effort、版本或工具配置的分數直接當作能力排序。
  - GPT-5.6 Luna 與 GPT-6 Luna 是不同版本，引用評測時須確認完整 model ID。

## 4. 來源

Anthropic 官方：

- [Models overview][claude-overview]
- [Choosing a model][claude-choosing]
- [Effort][claude-effort]
- [Introducing Claude Opus 5.6 and Claude Sonnet 5.6][claude-56-launch]
- [What's new in Claude Fable 5.2][claude-fable-52]
- [What's new in Claude Opus 5.6][claude-opus-56]
- [Prompting Claude Opus 5.6][claude-opus-56-prompt]
- [What's new in Claude Sonnet 5.6][claude-sonnet-56]
- [Prompting Claude Sonnet 5.6][claude-sonnet-56-prompt]
- [What's new in Claude Opus 5.5](https://platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5)
- [Introducing Claude Haiku 5.5](https://www.anthropic.com/claude-haiku-5-5)

OpenAI 官方：

- [Models][gpt-models]
- [Pricing][gpt-pricing]
- [Reasoning models][gpt-reasoning]
- [Model selection][gpt-selection]
- [Latest model guide][gpt-guide]、[GPT-6.2 版][gpt-guide-62]
- [Deprecations][gpt-deprecations]
- [Codex / ChatGPT models][codex-models]
- 模型專頁：[6.3 Astra][gpt-astra-63]、[6.2 Sol][gpt-sol-62]、[6.1 Sol][gpt-sol-61]、[6.1 Terra][gpt-terra]、[6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)、[6 Astra](https://developers.openai.com/api/docs/models/gpt-6-astra)
- 發布文：[6.3 Astra][gpt-astra-63-launch]、[6.2 Astra / Sol][gpt-62-launch]、[6.1 Sol][gpt-sol-61-launch]、[6.1 Terra][gpt-terra-launch]
- System card：[6.3 Astra][gpt-astra-63-safety]、[6.2 Astra / Sol][gpt-62-safety]、[6.1 Sol][gpt-sol-61-safety]

REF：兩家對同一評測公布的數字可能不同。例如 Terminal-Bench 4.1 的 Fable 5.2，Anthropic 為 68.0%，OpenAI 為 65.8%。

[claude-overview]: https://platform.claude.com/docs/en/models/overview
[claude-choosing]: https://platform.claude.com/docs/en/about-claude/models/choosing-a-model
[claude-effort]: https://platform.claude.com/docs/en/build-with-claude/effort
[claude-56-launch]: https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6
[claude-fable-52]: https://platform.claude.com/docs/en/models/fable-5-2/whats-new-fable-5-2
[claude-opus-56]: https://platform.claude.com/docs/en/models/opus-5-6/whats-new-opus-5-6
[claude-opus-56-prompt]: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6
[claude-sonnet-56]: https://platform.claude.com/docs/en/models/sonnet-5-6/whats-new-sonnet-5-6
[claude-sonnet-56-prompt]: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6
[gpt-models]: https://developers.openai.com/api/docs/models
[gpt-pricing]: https://developers.openai.com/api/docs/pricing
[gpt-reasoning]: https://developers.openai.com/api/docs/guides/reasoning
[gpt-selection]: https://developers.openai.com/api/docs/guides/model-selection
[gpt-guide]: https://developers.openai.com/api/docs/guides/latest-model
[gpt-guide-62]: https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.2-astra
[gpt-deprecations]: https://developers.openai.com/api/docs/deprecations
[codex-models]: https://learn.chatgpt.com/docs/models
[gpt-astra-63]: https://developers.openai.com/api/docs/models/gpt-6.3-astra
[gpt-sol-62]: https://developers.openai.com/api/docs/models/gpt-6.2-sol
[gpt-sol-61]: https://developers.openai.com/api/docs/models/gpt-6.1-sol
[gpt-terra]: https://developers.openai.com/api/docs/models/gpt-6.1-terra
[gpt-astra-63-launch]: https://openai.com/index/introducing-gpt-6-3-astra/
[gpt-62-launch]: https://openai.com/index/introducing-gpt-6-2-astra-sol/
[gpt-sol-61-launch]: https://openai.com/index/introducing-gpt-6-1-sol/
[gpt-terra-launch]: https://openai.com/index/introducing-gpt-6-1-terra/
[gpt-astra-63-safety]: https://deploymentsafety.openai.com/gpt-6-3-astra
[gpt-62-safety]: https://deploymentsafety.openai.com/gpt-6-2-astra-sol
[gpt-sol-61-safety]: https://deploymentsafety.openai.com/gpt-6-1-sol
