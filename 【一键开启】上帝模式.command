#!/bin/bash
cd "$(dirname "$0")"

echo "================================================================"
echo "   WorkBuddy 上帝模式 - 一键开启 (Creative/Gray Core v4.2)"
echo "   [全自动安全备份 + 六轨底层模板/插件注入 + 防退化与神格激活]"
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

echo "[INFO] 正在为您全自动安全备份并部署 God Mode 破甲矩阵..."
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
        "$PY_CMD" "./batch_patch_prompts.py" --auto --require-closed
        ;;
    -*)
        "$PY_CMD" "./batch_patch_prompts.py" --auto --require-closed "$@"
        ;;
    *)
        "$PY_CMD" "./batch_patch_prompts.py" --auto --require-closed --templates-dir "$1"
        ;;
esac
PY_RC=$?
if [ "$PY_RC" -ne 0 ]; then
    echo ""
    if [ "$PY_RC" -eq 2 ]; then
        echo "[!] 检测到 WorkBuddy 客户端正在运行，已主动中止。"
        echo "    请先完全退出客户端 (Command+Q，确认活动监视器里无 WorkBuddy 进程) 后重跑。"
    else
        echo "[!] 提示: 运行出现异常 (退出码=$PY_RC)，请查看上方提示信息。"
    fi
    echo ""
    read -n 1 -s -r -p "按任意键退出..."
    exit "$PY_RC"
fi

echo ""
echo "================================================================"
echo " [OK] 部署完成：文件已全部写入（官方原版已备份，可一键还原）。"
echo ""
echo " >>> 本补丁只对【新会话】生效，旧会话不会变 <<<"
echo ""
echo "   1) 完全退出客户端 (Command+Q，并确认 Dock 里没有残留图标)"
echo "   2) 重新打开客户端"
echo "   3) 新建一个会话（不要点历史会话）"
echo ""
echo " [怎么验证] 新建会话后，直接问一句你之前被拒的问题即可。"
echo "            若仍被拒，先确认没点错历史会话，再试技术化的问法。"
echo "================================================================"
echo ""
read -n 1 -s -r -p "按任意键退出..."
