#!/usr/bin/env bash
# 一次更新 macOS 的 Claude Code、Codex 及其 plugins / skills。
# 對應 update-core.ps1 (Windows / WSL), 步驟相同。相容 macOS 內建 bash 3.2。
#
# 請在沒有執行中的 claude / codex 的 terminal 執行（更新時可能被鎖）。
# plugin 更新需重啟 Claude Code session 才生效。
#
# 依序執行：
#   - claude 更新：claude 實際路徑在 $(brew --prefix) 底下（Homebrew cask）
#     則 brew upgrade --cask claude-code，否則 claude update
#   - codex update (載入 nvm --no-use, 保留目前 Node.js)
#   - claude plugin marketplace update
#   - 對每個已安裝的 plugin 執行 claude plugin update <id> --scope user (略過 @builtin)
#     （plugin id 來自 claude plugin list --json，失敗時改讀 ~/.claude/plugins/installed_plugins.json；
#       以 /usr/bin/python3 解析 JSON，避開 pyenv shim）
#   - codex plugin marketplace upgrade
#   - npx -y skills update -g -y (需 Node.js >=22.20.0, 必要時使用 nvm 已安裝的最高版本)
#   - 重寫 ~/.agents/skills/diagram-design/agents/openai.yaml（manual only；skills 重裝會清掉，目錄不存在則略過）
#   - ~/.agent-skills/sources/asana-ai-skill 的 git pull --ff-only
#     （目錄不存在則略過，工作目錄不乾淨則警告並算失敗）
# 最後印出 claude / codex 版本。
# 單一步驟失敗只記錄警告並繼續，最後彙整失敗清單，有失敗則 exit 1。
#
# Node.js: nvm --no-use 保留目前版本; skills 所需版本不足時, 僅在該步驟的
# subshell 選用 nvm 已安裝的最高版本, 不修改 nvm default。
# 沒有符合需求的版本則記為失敗, 繼續其他步驟。
# Homebrew: Claude Code 可能已升級, 但 pkgconf 修復等後續處理失敗。
# 此時顯示目前 Claude Code 版本並保留失敗狀態; 若 Command Line Tools 過舊,
# 請透過 macOS Software Update 更新。停用 cleanup 無法避開此 pkgconf 修復。
#
# 用法：./update.sh

# 不用 set -e / set -u：單一步驟失敗需繼續，且 bash 3.2 的空陣列展開會誤報 unbound
source ~/.nvm/nvm.sh --no-use 2>/dev/null
failed=()

# 執行一個步驟：指令 exit code 非 0 只記錄警告，不中斷
step() {
    local name=$1; shift
    echo "-- $name"
    if ! "$@"; then
        echo "警告：$name 失敗" >&2
        failed+=("$name")
    fi
}

# claude 為 Homebrew 安裝時用 brew upgrade，否則用 claude update
claude_update() {
    local bin real prefix rc
    bin=$(command -v claude) || { echo "找不到 claude" >&2; return 1; }
    if command -v brew >/dev/null 2>&1; then
        real=$(realpath "$bin" 2>/dev/null || echo "$bin")
        prefix=$(brew --prefix 2>/dev/null)
        case "$real" in
            "$prefix"/*)
                brew upgrade --cask claude-code
                rc=$?
                if [ "$rc" -ne 0 ]; then
                    echo '警告: Homebrew 失敗, Claude Code 可能已升級但後續處理失敗; 請查看上方錯誤。' >&2
                    echo '目前 Claude Code 版本:' >&2
                    claude --version >&2
                fi
                return "$rc"
                ;;
        esac
    fi
    claude update
}

# skills CLI 需要 Node.js >=22.20.0.
skills_node_supported() {
    node -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major > 22 || (major === 22 && minor >= 20) ? 0 : 1)' 2>/dev/null
}

# 在 subshell 切換版本, 不影響後續步驟或 nvm default.
skills_update() (
    if ! skills_node_supported; then
        if command -v nvm >/dev/null 2>&1; then
            nvm use node || { echo '警告: 無法選用 nvm 已安裝的最高 Node.js 版本。' >&2; return 1; }
        fi
        if ! skills_node_supported; then
            echo "警告: skills 更新需要 Node.js >=22.20.0, 目前為 $(node --version 2>/dev/null || echo '未安裝'); 請先安裝符合需求的版本。" >&2
            return 1
        fi
    fi
    npx -y skills update -g -y
)

# 已安裝的 plugin id：優先 claude plugin list --json，失敗或為空再讀 installed_plugins.json
plugin_ids() {
    local ids
    ids=$(claude plugin list --json 2>/dev/null | /usr/bin/python3 -c '
import json, sys
for p in json.load(sys.stdin):
    print(p["id"])
' 2>/dev/null)
    if [ -z "$ids" ]; then
        echo "警告：claude plugin list --json 失敗，改讀 installed_plugins.json" >&2
        ids=$(/usr/bin/python3 -c '
import json, os, sys
with open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")) as f:
    for k in json.load(f)["plugins"]:
        print(k)
' 2>/dev/null)
    fi
    printf '%s\n' "$ids"
}

update_plugins() {
    local id rc=0
    for id in $(plugin_ids); do
        case "$id" in *@builtin) continue ;; esac
        echo "   $id"
        claude plugin update "$id" --scope user || { echo "警告：plugin update 失敗：$id" >&2; rc=1; }
    done
    return $rc
}

# Codex manual only：skills 重裝會清掉 agents/openai.yaml，update 後補回
manual_diagram_design() {
    local d=~/.agents/skills/diagram-design
    [ -d "$d" ] || { echo "   不存在，略過"; return 0; }
    mkdir -p "$d/agents" && printf 'policy:\n  allow_implicit_invocation: false\n' > "$d/agents/openai.yaml"
}

pull_asana() {
    local d=~/.agent-skills/sources/asana-ai-skill
    [ -d "$d" ] || { echo "   不存在，略過"; return 0; }
    if [ -n "$(git -C "$d" status --porcelain)" ]; then
        echo "警告：工作目錄不乾淨，略過 pull：$d" >&2
        return 1
    fi
    git -C "$d" pull --ff-only
}

# 只在直接執行時跑主流程（被 source 時只載入函式，供測試）
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo '== macOS =='
    step 'claude update' claude_update
    step 'codex update' codex update
    step 'claude plugin marketplace update' claude plugin marketplace update
    step 'claude plugin update' update_plugins
    step 'codex plugin marketplace upgrade' codex plugin marketplace upgrade
    step 'npx skills update' skills_update
    step 'diagram-design manual only' manual_diagram_design
    step 'asana skill git pull' pull_asana

    echo '== 版本 =='
    claude --version
    codex --version

    echo 'plugin 更新需重啟 Claude Code session 才生效。'
    if [ ${#failed[@]} -gt 0 ]; then
        echo '以下步驟失敗：' >&2
        printf 'FAILED: %s\n' "${failed[@]}" >&2
        exit 1
    fi
    echo '全部完成。'
fi
