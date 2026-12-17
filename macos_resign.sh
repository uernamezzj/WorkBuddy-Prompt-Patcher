#!/bin/bash
# ==============================================================================
#  macOS 重签名工具 (WorkBuddy Prompt Patcher v4.2 专用)
# ==============================================================================
#  为什么需要它：
#    /Applications/WorkBuddy.app 是 Apple 公证过的 Developer ID 签名包。
#    一旦在 app.asar.unpacked 里改写 .tpl 模板，CodeResources 的资源哈希
#    就不再匹配 → codesign --verify 报 "a sealed resource is missing or invalid"，
#    spctl --assess 直接判定不可信，后续 macOS 版本可能拒绝启动。
#
#  本脚本把整个 bundle 按「由内到外」顺序 ad-hoc 重签一遍：
#    1) 先清理残留隔离属性 (xattr -cr)，避免阻断签名
#    2) 先签所有「叶子」Mach-O 原生组件（不注入进程 entitlements，排除纯文本脚本）：
#       - Contents/Frameworks 下的动态库与辅助二进制（如 Electron Framework 的
#         Libraries/libffmpeg.dylib、libEGL.dylib、libGLESv2.dylib、libvk_swiftshader.dylib，
#         Helpers/chrome_crashpad_handler，Squirrel 的 Resources/ShipIt 等）
#       - Contents/Resources 与 app.asar.unpacked 下的 .dylib / .node / 原生 Mach-O CLI
#         (如 betterleaks / sandbox-cli / codebuddy)，避免 Team ID 不一致被 dyld 拒载
#    3) 按路径深度倒序签所有嵌套 bundle：
#       - .framework 仅做标准 ad-hoc 签名（不附加进程级 entitlements）
#       - .app / .appex / .xpc 仅保留 Electron V8 JIT 必需的非受限 entitlements
#    4) 最后签外层主 .app bundle（附非受限 JIT entitlements，不原样照搬腾讯 Developer ID
#       受限 entitlements 与 flags=runtime，防止 Apple Silicon / macOS Sonoma+ 被 AMFI SIGKILL）
#
#  用法: ./macos_resign.sh ["/Applications/WorkBuddy.app"]
# ==============================================================================

APP="${1:-/Applications/WorkBuddy.app}"
APP="${APP%/}"

if [ ! -d "$APP" ]; then
  echo "[!] 找不到应用包: $APP"
  exit 1
fi

if ! command -v codesign >/dev/null 2>&1; then
  echo "[!] 系统未提供 codesign，无法重签。"
  exit 1
fi

echo "==> 目标: $APP"

xattr -cr "$APP" 2>/dev/null || true

TMP_ENT="$(mktemp -t wb_entitlements.XXXXXX.plist)"
trap 'rm -f "$TMP_ENT"' EXIT
cat > "$TMP_ENT" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>com.apple.security.cs.allow-jit</key>
  <true/>
  <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
  <true/>
  <key>com.apple.security.cs.disable-library-validation</key>
  <true/>
  <key>com.apple.security.cs.allow-dyld-environment-variables</key>
  <true/>
</dict>
</plist>
PLIST

sign_leaf() {
  local target="$1"
  codesign --force --sign - --timestamp=none "$target" >/dev/null 2>&1
}

sign_framework_bundle() {
  local target="$1"
  codesign --force --sign - --timestamp=none "$target" >/dev/null 2>&1
}

sign_app_bundle() {
  local target="$1"
  codesign --force --sign - \
    --entitlements "$TMP_ENT" \
    --timestamp=none "$target" >/dev/null 2>&1
}

is_macho() {
  /usr/bin/file -b "$1" 2>/dev/null | grep -q 'Mach-O'
}

# --- 1. 收集全包叶子 Mach-O：Frameworks/Libraries/*.dylib + Helpers + ShipIt + Resources/*.dylib/*.node/CLI ---
# 兼容 macOS BSD find：改用 -print0 遍历并在 bash 内按扩展名/[ -x ]+file 精准判定
LEAF_FILES=()
if [ -d "$APP/Contents" ]; then
  while IFS= read -r -d '' cand; do
    # 跳过由外层 .app / .appex / .xpc 统一签名的主二进制
    case "$cand" in
      */Contents/MacOS/*) continue ;;
    esac
    # 仅检测动态库、Node 原生扩展或带执行权限的候选文件
    case "$cand" in
      *.dylib|*.node|*.so) ;;
      *) [ -x "$cand" ] || continue ;;
    esac
    # 跳过 .framework 的主二进制 (Versions/<ver>/<FrameworkName>)，交由步骤 4 签框架本身
    case "$cand" in
      *.framework/Versions/*/*)
        fw_dir="${cand%%.framework/Versions/*}"
        fw_name="$(basename "$fw_dir")"
        cand_base="$(basename "$cand")"
        if [ "$cand_base" = "$fw_name" ]; then
          continue
        fi
        ;;
    esac
    # 严格过滤 Mach-O，绝不误签 .sh / .js / .py 等纯文本可执行脚本
    if is_macho "$cand"; then
      LEAF_FILES+=("$cand")
    fi
  done < <(find "$APP/Contents" -type f -print0 2>/dev/null)
fi

# --- 2. 收集嵌套 bundle ---
BUNDLES="$(find "$APP" \
  \( -name '*.app' -o -name '*.framework' -o -name '*.appex' -o -name '*.xpc' \) \
  -type d 2>/dev/null | grep -Fxv "$APP" | sort)"

# --- 3. 先签叶子 Mach-O（最内层） ---
LC=0
for bin in "${LEAF_FILES[@]}"; do
  [ -z "$bin" ] && continue
  if sign_leaf "$bin"; then LC=$((LC + 1)); fi
done
if [ "$LC" -eq 0 ] && [ -d "$APP/Contents" ]; then
  RAW_NATIVE_CNT="$(find "$APP/Contents" -type f \( -name '*.dylib' -o -name '*.node' \) 2>/dev/null | wc -l | tr -d ' ')"
  if [ "${RAW_NATIVE_CNT:-0}" -gt 0 ]; then
    echo "[WARN] 检测到 ${RAW_NATIVE_CNT} 个 .dylib/.node 但叶子 Mach-O 重签数为 0，请检查 /usr/bin/file 输出与文件权限"
  fi
fi

# --- 4. 再签嵌套 bundle，深度倒序（内层先、外层后） ---
SORTED="$(printf '%s\n' "$BUNDLES" | awk '{print length($0)"\t"$0}' | sort -rn | cut -f2-)"
BC=0
while IFS= read -r item; do
  [ -z "$item" ] && continue
  case "$item" in
    *.framework)
      if sign_framework_bundle "$item"; then BC=$((BC + 1)); fi
      ;;
    *)
      if sign_app_bundle "$item"; then BC=$((BC + 1)); fi
      ;;
  esac
done <<< "$SORTED"

echo "==> 已重签: $BC 个嵌套 bundle + $LC 个 Mach-O 二进制/动态库"

# --- 5. 最后签外层主 bundle ---
if sign_app_bundle "$APP"; then
  echo "==> 已重签外层 bundle"
else
  echo "[!] 外层 bundle 重签失败"
  exit 1
fi

# --- 6. 校验 ---
echo "==> 校验签名完整性..."
VERIFY_OUT="$(codesign --verify --deep --strict "$APP" 2>&1)"
VERIFY_RC=$?
if [ "$VERIFY_RC" -eq 0 ] && [ -z "$VERIFY_OUT" ]; then
  echo "    [OK] codesign --verify --deep --strict 通过"
  exit 0
else
  echo "    [!!] codesign 校验未通过 (exit=$VERIFY_RC):"
  echo "$VERIFY_OUT" | head -8
  exit 1
fi
