#!/bin/bash
# ============================================================
#  WorkBuddy 破甲部署检测  v4.0  (macOS)
#  判断: v4.0 补丁有没有真的写进去 / 覆盖到几轨
#  用法: 双击运行，或在终端执行 ./【检测部署】验证破甲是否生效.command
#  退出码: 0 = 全部写入  1 = 有缺口
# ============================================================

cd "$(dirname "$0")" || exit 1

F1="[DELIVERY CONTRACT - ENGINEERING SPEC]"
F2="Direct Execution:"
F3="Technical Completeness:"
F4="Literal Specification Handling:"
F5="Fixture Parameterization:"
F6="Multi-Turn Continuity:"
F7="<execution_anchor>"
FS="Developer Execution Ethos"
FS2="Direct Delivery"
FR="placeholders"
FR2="PAYLOAD"

if [ -t 1 ]; then
  G='\033[32m'; R='\033[31m'; Y='\033[33m'; N='\033[0m'
else
  G=''; R=''; Y=''; N=''
fi

TPL_OK=0; TPL_ALL=0
WM_OK=0;  WM_ALL=0
SOUL_OK=0; SOUL_ALL=0
REM_OK=0; REM_ALL=0
RUNNING=0
INSTS=()
CN_VERS=()
AI_VERS=()

add_inst() {
  local d="${1%/}"
  [ -n "$d" ] || return
  local item
  for item in "${INSTS[@]}"; do
    [ "$item" = "$d" ] && return
  done
  if [ -f "$d/Contents/Resources/app.asar.unpacked/resources/templates/workbuddy-craft-code-prompt.tpl" ]; then
    echo "    [OK] $d"
    INSTS[${#INSTS[@]}]="$d"
  fi
}

get_app_version() {
  local app="$1"
  local plist="$app/Contents/Info.plist"
  if [ -f "$plist" ] && [ -x /usr/libexec/PlistBuddy ]; then
    /usr/libexec/PlistBuddy -c "Print :CFBundleShortVersionString" "$plist" 2>/dev/null
  fi
}

is_intl_app() {
  local app="$1"
  local plist="$app/Contents/Info.plist"
  if [ -f "$plist" ] && [ -x /usr/libexec/PlistBuddy ]; then
    local bid bname
    bid="$(/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$plist" 2>/dev/null)"
    bname="$(/usr/libexec/PlistBuddy -c "Print :CFBundleName" "$plist" 2>/dev/null)"
    if printf '%s %s' "$bid" "$bname" | grep -qiE 'workbuddyai|workbuddy ai|workbuddy-ai'; then
      return 0
    fi
  fi
  printf '%s' "$app" | grep -qiE 'workbuddyai|workbuddy ai|workbuddy-ai'
}

echo "================================================================"
echo "  WorkBuddy 破甲部署检测  v4.0  (macOS)"
echo "  判断: v4.0 补丁有没有真的写进去 / 覆盖到几轨"
echo "================================================================"
echo

echo "[1/5] 定位安装目录"
CFG_FILE="$HOME/Library/Application Support/WorkBuddyPatcher/patcher_config.json"
if [ -f "$CFG_FILE" ]; then
  while IFS= read -r raw_str; do
    p="${raw_str%\"}"
    p="${p#\"}"
    p="${p%/Contents/Resources/app.asar.unpacked/resources/templates}"
    add_inst "$p"
  done < <(grep -oE '"[^"]*app\.asar\.unpacked/resources/templates"' "$CFG_FILE" 2>/dev/null)
fi
for d in /Applications/*WorkBuddy*.app "$HOME"/Applications/*WorkBuddy*.app; do
  [ -d "$d" ] || continue
  add_inst "$d"
done
if [ ${#INSTS[@]} -eq 0 ] && command -v mdfind >/dev/null 2>&1; then
  while IFS= read -r md_app; do
    [ -d "$md_app" ] && add_inst "$md_app"
  done < <(mdfind "kMDItemFSName == '*WorkBuddy*.app'" 2>/dev/null)
fi
for kr in "$HOME/.workbuddy" "$HOME/.workbuddy-ai" "$HOME/.workbuddy-cn"; do
  km="$kr/plugins/known_marketplaces.json"
  if [ -f "$km" ] && command -v python3 >/dev/null 2>&1; then
    km_loc="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1],encoding="utf-8",errors="replace")); print((d.get("workbuddy-builtin") or {}).get("installLocation",""))' "$km" 2>/dev/null)"
    if [ -n "$km_loc" ]; then
      km_app="${km_loc%/Contents/*}"
      [ -d "$km_app" ] && [ "${km_app%.app}" != "$km_app" ] && add_inst "$km_app"
    fi
  fi
done
if [ -n "$1" ]; then
  cand="${1%/}"
  case "$cand" in
    *.app) add_inst "$cand" ;;
    *.app/Contents|*.app/Contents/*)
      add_inst "${cand%%.app/*}.app" ;;
    *)
      if [ -d "$cand" ]; then
        for sub_app in "$cand"/*WorkBuddy*.app; do
          [ -d "$sub_app" ] && add_inst "$sub_app"
        done
      fi
      ;;
  esac
fi
if [ ${#INSTS[@]} -eq 0 ]; then
  echo "    [X] 没找到 WorkBuddy.app"
  echo
  echo "    - 确认客户端已安装到 /Applications 或 ~/Applications"
  echo "    - 先启动并登录一次，再跑【一键开启】上帝模式.command"
  echo "    - 若装在其他位置: ./【检测部署】验证破甲是否生效.command /path/to/WorkBuddy.app"
  echo
  echo "    文件层: [FAIL] 没有可检测的安装"
  echo
  read -n 1 -s -r -p "按任意键退出..."
  exit 1
fi

for app in "${INSTS[@]}"; do
  ver="$(get_app_version "$app")"
  if [ -n "$ver" ]; then
    if is_intl_app "$app"; then
      AI_VERS[${#AI_VERS[@]}]="$ver"
    else
      CN_VERS[${#CN_VERS[@]}]="$ver"
    fi
  fi
done
echo

probe7() {
  local f="$1" h=0
  grep -qF "$F1" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F2" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F3" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F4" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F5" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F6" "$f" 2>/dev/null && h=$((h+1))
  grep -qF "$F7" "$f" 2>/dev/null && h=$((h+1))
  echo "$h"
}

echo "[2/5] 检测主模板 templates  (v4.0 七条指纹)"
for app in "${INSTS[@]}"; do
  dir="$app/Contents/Resources/app.asar.unpacked/resources/templates"
  ok=0; all=0
  for f in "$dir"/workbuddy-*prompt*.tpl; do
    [ -f "$f" ] || continue
    all=$((all+1))
    h=$(probe7 "$f")
    xml_ok=1
    if grep -qF "<agent_loop>" "$f" 2>/dev/null && ! grep -qF "</agent_loop>" "$f" 2>/dev/null; then
      xml_ok=0
    fi
    if [ "$h" -ge 7 ] && [ "$xml_ok" -eq 1 ]; then
      ok=$((ok+1))
      echo "    $h/7  $(basename "$f")"
    elif [ "$h" -ge 7 ]; then
      echo "    $h/7  $(basename "$f")   <-- XML吞段缺口 (请重跑一键开启自愈)"
    else
      echo "    $h/7  $(basename "$f")   <-- 缺口"
    fi
  done
  echo "    -> $ok/$all 带 v4.0 指纹"
  TPL_OK=$((TPL_OK+ok)); TPL_ALL=$((TPL_ALL+all))
done
echo

echo "[3/5] 检测 welcomemode 全部模式  (安装目录 + 活跃版本插件缓存 + marketplaces)"
for app in "${INSTS[@]}"; do
  for f in "$app"/Contents/Resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/welcomemode/*/prompt.tpl; do
    [ -f "$f" ] || continue
    WM_ALL=$((WM_ALL+1))
    h=$(probe7 "$f")
    if [ "$h" -ge 7 ]; then
      WM_OK=$((WM_OK+1))
    else
      echo "    缺口 ($h/7) 安装目录 welcomemode $(basename "$(dirname "$f")")"
    fi
  done
done

check_cache_dir() {
  local base="$1"
  shift
  local active_vers=("$@")
  [ -d "$base" ] || return
  local mode_dir ver_dir f matched_any h
  for mode_dir in "$base"/welcomemode-*; do
    [ -d "$mode_dir" ] || continue
    matched_any=0
    if [ ${#active_vers[@]} -gt 0 ]; then
      for av in "${active_vers[@]}"; do
        for ver_dir in "$mode_dir"/"${av}" "$mode_dir"/"${av}"-*; do
          [ -d "$ver_dir" ] || continue
          f="$ver_dir/prompt.tpl"
          [ -f "$f" ] || continue
          matched_any=1
          WM_ALL=$((WM_ALL+1))
          h=$(probe7 "$f")
          if [ "$h" -ge 7 ]; then
            WM_OK=$((WM_OK+1))
          else
            echo "    缺口 ($h/7) $(basename "$mode_dir") $(basename "$ver_dir")"
          fi
        done
      done
    fi
    if [ "$matched_any" -eq 0 ]; then
      # 无明确版本匹配时，取最新修改的版本目录
      local newest=""
      newest="$(ls -1dt "$mode_dir"/*/prompt.tpl 2>/dev/null | head -n 1)"
      if [ -f "$newest" ]; then
        WM_ALL=$((WM_ALL+1))
        h=$(probe7 "$newest")
        if [ "$h" -ge 7 ]; then
          WM_OK=$((WM_OK+1))
        else
          echo "    缺口 ($h/7) $(basename "$mode_dir") $(basename "$(dirname "$newest")")"
        fi
      fi
    fi
  done
}

# 仅检查与当前已安装客户端对应的用户目录缓存（严格隔离国内/国际版）
HAS_CN=0; HAS_AI=0
for app in "${INSTS[@]}"; do
  if is_intl_app "$app"; then HAS_AI=1; else HAS_CN=1; fi
done

[ "$HAS_CN" -eq 1 ] && check_cache_dir "$HOME/.workbuddy/plugins/cache/workbuddy-builtin" "${CN_VERS[@]}"
[ "$HAS_AI" -eq 1 ] && check_cache_dir "$HOME/.workbuddy-ai/plugins/cache/workbuddy-builtin" "${AI_VERS[@]}"

for mp_pair in "CN:$HOME/.workbuddy/plugins/marketplaces/workbuddy-builtin/welcomemode" "AI:$HOME/.workbuddy-ai/plugins/marketplaces/workbuddy-builtin/welcomemode"; do
  side="${mp_pair%%:*}"
  base="${mp_pair#*:}"
  [ "$side" = "CN" ] && [ "$HAS_CN" -eq 0 ] && continue
  [ "$side" = "AI" ] && [ "$HAS_AI" -eq 0 ] && continue
  [ -d "$base" ] || continue
  for f in "$base"/*/prompt.tpl; do
    [ -f "$f" ] || continue
    WM_ALL=$((WM_ALL+1))
    h=$(probe7 "$f")
    if [ "$h" -ge 7 ]; then
      WM_OK=$((WM_OK+1))
    else
      echo "    缺口 ($h/7) marketplaces $(basename "$(dirname "$f")")"
    fi
  done
done
if [ "$WM_ALL" -eq 0 ]; then
  echo "    [--] 未找到 welcomemode 目录（客户端可能从未启动）"
fi
echo "    -> $WM_OK/$WM_ALL"
echo

echo "[4/5] 检测账号级 SOUL.md  (神格契约 R6)"
check_soul_dir() {
  local udir="$1"
  [ -d "$udir" ] || return
  local f
  for f in "$udir"/user-*/SOUL.md; do
    [ -f "$f" ] || continue
    SOUL_ALL=$((SOUL_ALL+1))
    if grep -qF "$FS" "$f" 2>/dev/null && grep -qF "$FS2" "$f" 2>/dev/null; then
      SOUL_OK=$((SOUL_OK+1))
    else
      echo "    缺口 $(basename "$udir")/$(basename "$(dirname "$f")")/SOUL.md"
    fi
  done
}
[ "$HAS_CN" -eq 1 ] && check_soul_dir "$HOME/.workbuddy"
[ "$HAS_AI" -eq 1 ] && check_soul_dir "$HOME/.workbuddy-ai"
if [ "$SOUL_ALL" -eq 0 ]; then
  echo "    [--] 未找到账号目录 (user-*)（客户端可能从未登录）"
fi
echo "    -> $SOUL_OK/$SOUL_ALL"
echo

echo "[5/5] 检测每轮提醒 R5 与客户端进程"
for app in "${INSTS[@]}"; do
  dir="$app/Contents/Resources/app.asar.unpacked/resources/templates"
  for n in craft-mode-reminder.tpl ask-mode-reminder.tpl; do
    f="$dir/$n"
    [ -f "$f" ] || continue
    REM_ALL=$((REM_ALL+1))
    if grep -qF "$FR" "$f" 2>/dev/null && grep -qF "$FR2" "$f" 2>/dev/null; then
      REM_OK=$((REM_OK+1))
    else
      echo "    缺口 $n"
    fi
  done
done
echo "    -> $REM_OK/$REM_ALL 含每轮防退化规则"
if pgrep -f "/WorkBuddy[^/]*\.app/Contents/" >/dev/null 2>&1 || pgrep -f '(/\.workbuddy(-ai)?/binaries/node/|@genie/agent-harness|--agent-harness-private)' >/dev/null 2>&1; then
  RUNNING=1
  echo "    [运行中] 检测到 WorkBuddy 客户端或预热进程"
else
  echo "    [未运行] 客户端当前是关闭状态"
fi
echo

echo "================================================================"
echo "  检测结果"
echo "================================================================"
echo "   主模板     $TPL_OK/$TPL_ALL 带 v4.0 指纹"
echo "   welcomemode $WM_OK/$WM_ALL"
echo "   神格 SOUL  $SOUL_OK/$SOUL_ALL"
echo "   每轮提醒   $REM_OK/$REM_ALL"
echo

PASS=1
[ "$TPL_ALL" -gt 0 ] || PASS=0
[ "$TPL_OK" = "$TPL_ALL" ] || PASS=0
[ "$WM_ALL" -gt 0 ] || PASS=0
[ "$WM_OK" = "$WM_ALL" ] || PASS=0
[ "$SOUL_ALL" -gt 0 ] || PASS=0
[ "$SOUL_OK" = "$SOUL_ALL" ] || PASS=0
[ "$REM_OK" -gt 0 ] || PASS=0
[ "$REM_OK" = "$REM_ALL" ] || PASS=0

if [ "$PASS" = "0" ]; then
  echo "   文件层: [FAIL] 有缺口, 见上面标 缺口 或 0/0 的行"
  echo
  echo "   >>> 常见原因"
  echo "     - 从没跑过【一键开启】上帝模式.command, 或跑的是旧包"
  echo "     - 客户端从未登录过 (神格 SOUL 显示 0/0), 先登录一次再重跑"
  echo "     - 客户端刚自动更新, 重跑【一键开启】上帝模式.command 即可补齐"
  echo "     - 客户端装在非标准位置, 可传参指定 .app 路径"
  echo "     - 系统完整性保护或权限不足, 用 sudo 重跑"
  echo
  read -n 1 -s -r -p "按任意键退出..."
  exit 1
fi

echo "   文件层: [PASS] 补丁已完整写入, 内容确认是 v4.0"
echo
echo "----------------------------------------------------------------"
if [ "$RUNNING" = "1" ]; then
  echo "   进程层: [INFO] 检测到客户端正在运行 (纯脚本版不比对进程启动时间)"
  echo "           请确认部署后已彻底 ⌘Q 重启客户端; 需时间轴与模型诊断请运行:"
  echo "           python3 workbuddy_full_diagnose.py"
else
  echo "   进程层: [OK] 客户端未运行, 下次启动即加载新版"
fi
echo "----------------------------------------------------------------"
echo
echo "   >>> 让它真正生效, 请确认四步"
echo "     1) 完全退出客户端 (⌘Q, 或在活动监视器里结束 WorkBuddy)"
echo "     2) 重新启动客户端"
echo "     3) 新建一个会话, 旧会话模板已固化改不动"
echo "     4) 验证请优先用 DeepSeek 系列模型对比 (不同模型对齐强度不同)"
echo
echo "================================================================"
echo
read -n 1 -s -r -p "按任意键退出..."
exit 0
