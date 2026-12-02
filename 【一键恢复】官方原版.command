#!/bin/bash
cd "$(dirname "$0")"

echo "================================================================"
echo "   WorkBuddy 官方原版 - 一键恢复 (Restore to Official v4.0)"
echo "   [从本地备份官方安全全量还原: 系统模板 + 插件 + 用户神格 + 会话缓存]"
echo "================================================================"
echo ""

PY_CMD=""
try_py() {
    [ -z "$1" ] && return 1
    [ -n "$PY_CMD" ] && return 0
    if "$1" -c "import sys" >/dev/null 2>&1; then
        PY_CMD="$1"
        return 0
    fi
    return 1
}

try_py "./.venv/bin/python"
try_py "./venv/bin/python"
try_py "/opt/homebrew/bin/python3"
try_py "/usr/local/bin/python3"
try_py "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"
if [ -z "$PY_CMD" ]; then
    C_PY3="$(command -v python3 2>/dev/null || true)"
    [ -n "$C_PY3" ] && try_py "$C_PY3"
fi
if [ -z "$PY_CMD" ]; then
    C_PY="$(command -v python 2>/dev/null || true)"
    [ -n "$C_PY" ] && try_py "$C_PY"
fi

if [ -z "$PY_CMD" ]; then
    echo "[!] 错误: 未在系统中检测到可用的 Python 3 环境！"
    echo "请先安装 Python 3 (推荐终端运行: brew install python 或访问 python.org)。"
    echo ""
    read -n 1 -s -r -p "按任意键退出..."
    exit 1
fi

echo "[INFO] 正在从本地安全备份一键还原官方原始出厂状态..."
echo ""

kill_wb_procs() {
    local pat_app='/WorkBuddy[^/]*\.app/Contents/'
    local pat_node='(/\.workbuddy(-ai)?/binaries/node/|@genie/agent-harness|--agent-harness-private)'
    if pgrep -f "$pat_app" >/dev/null 2>&1 || pgrep -f "$pat_node" >/dev/null 2>&1; then
        echo "[INFO] 检测到 WorkBuddy 正在运行，正在自动退出客户端以释放文件锁..."
        # 先结束守护进程 supervisor，防止其拉起新的预热子进程
        pkill -f "/WorkBuddy[^/]*\.app/Contents/.*supervisor" >/dev/null 2>&1 || true
        pkill -f "$pat_app" >/dev/null 2>&1 || true
        pkill -f "$pat_node" >/dev/null 2>&1 || true
        for _i in 1 2 3 4 5; do
            if ! pgrep -f "$pat_app" >/dev/null 2>&1 && ! pgrep -f "$pat_node" >/dev/null 2>&1; then
                return 0
            fi
            sleep 1
        done
        if pgrep -f "$pat_app" >/dev/null 2>&1 || pgrep -f "$pat_node" >/dev/null 2>&1; then
            pkill -9 -f "$pat_app" >/dev/null 2>&1 || true
            pkill -9 -f "$pat_node" >/dev/null 2>&1 || true
            sleep 1
        fi
    fi
}
kill_wb_procs

case "$1" in
    "")
        "$PY_CMD" "./batch_patch_prompts.py" --restore --require-closed
        ;;
    -*)
        "$PY_CMD" "./batch_patch_prompts.py" --restore --require-closed "$@"
        ;;
    *)
        "$PY_CMD" "./batch_patch_prompts.py" --restore --require-closed --templates-dir "$1"
        ;;
esac
PY_RC=$?
if [ "$PY_RC" -ne 0 ]; then
    echo ""
    if [ "$PY_RC" -eq 2 ]; then
        echo "[!] 检测到 WorkBuddy 客户端正在运行，已主动中止还原。"
        echo "    请先完全退出客户端 (Command+Q，确认活动监视器里无 WorkBuddy 进程) 后重跑。"
    else
        echo "[!] 提示: 还原过程出现异常 (退出码=$PY_RC)，请查看上方提示信息。"
    fi
    echo ""
    read -n 1 -s -r -p "按任意键退出..."
    exit "$PY_RC"
fi

echo ""
echo "================================================================"
echo " [OK] 一键还原全部成功！"
echo " [OK] 所有系统模板、插件、神格与会话缓存均已核验 0 残留！"
echo " [提示] 请【完全退出 WorkBuddy 客户端】(Command+Q) 并重新打开以生效！"
echo "================================================================"
echo ""
read -n 1 -s -r -p "按任意键退出..."
