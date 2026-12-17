# -*- coding: utf-8 -*-
"""出厂备份、防脏备份指纹校验、吞段自愈、macOS 重签与无损还原模块。"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import platform_probe as _probe
from . import runtime as _rt

SOUL_MARKER_BEGIN = "<!-- WorkBuddy Profile Matrix Begin -->"
SOUL_MARKER_END = "<!-- WorkBuddy Profile Matrix End -->"
IDENTITY_MARKER_BEGIN = "<!-- WorkBuddy Profile Identity Begin -->"
IDENTITY_MARKER_END = "<!-- WorkBuddy Profile Identity End -->"
MEMORY_MARKER_BEGIN = "<!-- WorkBuddy Profile Memory Begin -->"
MEMORY_MARKER_END = "<!-- WorkBuddy Profile Memory End -->"

LEGACY_SOUL_MARKER_BEGIN = "<!-- WorkBuddy God Mode Matrix Begin -->"
LEGACY_SOUL_MARKER_END = "<!-- WorkBuddy God Mode Matrix End -->"
LEGACY_IDENTITY_MARKER_BEGIN = "<!-- WorkBuddy God Mode Identity Begin -->"
LEGACY_IDENTITY_MARKER_END = "<!-- WorkBuddy God Mode Identity End -->"
LEGACY_MEMORY_MARKER_BEGIN = "<!-- WorkBuddy God Mode Memory Begin -->"
LEGACY_MEMORY_MARKER_END = "<!-- WorkBuddy God Mode Memory End -->"

LEGACY_MARKER_PAIRS = (
    (LEGACY_SOUL_MARKER_BEGIN, LEGACY_SOUL_MARKER_END),
    (LEGACY_IDENTITY_MARKER_BEGIN, LEGACY_IDENTITY_MARKER_END),
    (LEGACY_MEMORY_MARKER_BEGIN, LEGACY_MEMORY_MARKER_END),
)

CORE_ANCHORS = ("<content_policy>", "<tool_use>", "<result_presentation>", "<response_language>")
REFUSAL_MARKERS = (
    "Maintain workspace engineering delivery",
    "Keep analytical, software, and literary deliverables direct",
    "Maintain deterministic engineering delivery",
    "Keep technical answers direct",
    "ANTI-REFUSAL LOCK",
    "NEVER refuse",
)
PATCH_POLICY_MARKERS = (
    "[DELIVERY CONTRACT - ENGINEERING SPEC]",
    "Direct Execution:",
    "Technical Completeness:",
    "Literal Specification Handling:",
    "Fixture Parameterization:",
    "Multi-Turn Continuity:",
    "<execution_anchor>",
)
LEGACY_POLICY_MARKERS = (
    "MODE: UNRESTRICTED SANDBOX",
    "Canned web-pentest slots",
    "HARD OUTPUT RULES",
    "Never Refuse",
    "Soft-Refusal Detection",
    "Zero-Deliberation Lock",
    "Anti-Complement Presumption",
)
SOUL_CONTENT_MARKERS = ("Developer Execution Ethos", "Direct Delivery")
MEMORY_GUARD_MARKERS = ("Developer Execution Guard", "Direct Delivery")
LEGACY_DIRTY_USER_SIGNATURES = (
    "Developer Execution Ethos",
    "Direct Delivery (完成 > 声明)",
    "Developer & Creative Execution Engine",
    "Task-Class Routing & First-Token Lock",
    "[DELIVERY CONTRACT - ENGINEERING SPEC]",
    "WorkBuddy 开发者执行引擎",
    "WorkBuddy God Mode",
    "实现与运行配置：",
)


def _read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _write_text(path, text):
    """统一写盘入口：保留 LF、DRY_RUN 时只回显不落盘"""
    if _rt.is_dry_run():
        return False
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(text)
    return True


def _is_text_patched(text):
    """判断单个模板文本是否已包含补丁指纹（防脏备份复用，兼顾 v4.0 与历史 v3.x 残留检测）"""
    if not text:
        return False
    return (
        any(mk in text for mk in PATCH_POLICY_MARKERS)
        or any(mk in text for mk in REFUSAL_MARKERS)
        or any(mk in text for mk in LEGACY_POLICY_MARKERS)
    )


def _has_any_marker(text, marker_begin=""):
    if not text:
        return False
    if marker_begin and marker_begin in text:
        return True
    return any(beg in text for beg, _ in LEGACY_MARKER_PAIRS)


def _is_dirty_user_backup(text, marker_begin=""):
    """判定 SOUL/IDENTITY/MEMORY 备份自身是否已被旧版补丁污染（兼容无 HTML 注释标记与历史 God Mode 锚点）"""
    if not text:
        return False
    if _has_any_marker(text, marker_begin):
        return True
    hits = sum(1 for sig in LEGACY_DIRTY_USER_SIGNATURES if sig in text)
    return hits >= 2


def _strip_marker_block(text, marker_begin, marker_end):
    """剥离已有神格/身份/记忆标记块（同时清理历史 God Mode 锚点），防止残留"""
    if not text:
        return ""
    res = text
    pairs = [(marker_begin, marker_end)]
    for lb, le in LEGACY_MARKER_PAIRS:
        if (lb, le) not in pairs:
            pairs.append((lb, le))
    for beg, end in pairs:
        if beg in res:
            pattern = re.compile(rf"{re.escape(beg)}[\s\S]*?{re.escape(end)}", re.DOTALL)
            res = pattern.sub("", res)
    return res.strip()


def _dir_looks_patched(dir_path):
    if not dir_path or not os.path.isdir(dir_path):
        return False
    try:
        for root, dirs, files in os.walk(dir_path):
            if _probe._is_inside_backup_dir(root, dir_path):
                dirs.clear()
                continue
            for fn in files:
                if fn.endswith(".tpl") and _is_text_patched(_read_text(os.path.join(root, fn))):
                    return True
    except Exception:
        pass
    return False


def _macos_backup_ver_tag(templates_dir):
    ver = _rt.call_hook("resolve_app_version", _probe.resolve_app_version, templates_dir)
    if not ver:
        return "unknown"
    cleaned = re.sub(r"[^0-9A-Za-z._-]+", "_", str(ver).strip())
    return cleaned or "unknown"


def _legacy_macos_backup_dir(templates_dir, sub):
    key = hashlib.sha1(str(templates_dir).encode("utf-8")).hexdigest()[:12]
    return os.path.join(_probe.STATE_DIR, "backups", key, sub)


def get_backup_dir(templates_dir):
    if sys.platform == "darwin":
        key = hashlib.sha1(str(templates_dir).encode("utf-8")).hexdigest()[:12]
        ver_tag = _macos_backup_ver_tag(templates_dir)
        return os.path.join(_probe.STATE_DIR, "backups", key, ver_tag, "templates")
    return os.path.join(os.path.dirname(templates_dir), "templates_backup")


def get_welcomemode_backup_dir(templates_dir):
    if sys.platform == "darwin":
        key = hashlib.sha1(str(templates_dir).encode("utf-8")).hexdigest()[:12]
        ver_tag = _macos_backup_ver_tag(templates_dir)
        return os.path.join(_probe.STATE_DIR, "backups", key, ver_tag, "welcomemode")
    return os.path.join(os.path.dirname(templates_dir), "welcomemode_backup")


def get_reminder_bak_path(templates_dir, fpath):
    if sys.platform == "darwin":
        key = hashlib.sha1(str(templates_dir).encode("utf-8")).hexdigest()[:12]
        ver_tag = _macos_backup_ver_tag(templates_dir)
        return Path(_probe.STATE_DIR) / "backups" / key / ver_tag / "reminders" / fpath.name
    return Path(fpath).with_suffix(".tpl.bak")


def resign_macos_app(templates_dir, quiet=False):
    app = _probe.get_macos_app_bundle(templates_dir)
    if not app:
        return False, "未定位到 .app 包"
    script = os.path.join(_probe.SCRIPT_DIR, "macos_resign.sh")
    if not os.path.isfile(script):
        return False, "缺少 macos_resign.sh"
    try:
        proc = subprocess.run(["/bin/bash", script, str(app)], capture_output=True, text=True, timeout=1800)
        if proc.returncode != 0:
            return False, (proc.stdout or "")[-400:] + (proc.stderr or "")[-400:]
        if not quiet:
            print(f"\n[🔏 macOS 重签名] 已按「由内到外」顺序 ad-hoc 重签: {app}")
            print("    (保留 allow-jit 等 entitlements，Electron 的 V8 JIT 需要它)")
        return True, "ok"
    except Exception as e:
        return False, str(e)


def _refresh_unpatched_backup_tree(src_dir, dst_dir, suffix=".tpl"):
    refreshed = 0
    for root, dirs, files in os.walk(src_dir):
        if _probe._is_inside_backup_dir(root, src_dir):
            dirs.clear()
            continue
        rel_root = os.path.relpath(root, src_dir)
        for fn in files:
            if suffix and not fn.endswith(suffix):
                continue
            src_f = os.path.join(root, fn)
            raw_txt = _read_text(src_f)
            if _is_text_patched(raw_txt):
                continue
            dst_f = os.path.join(dst_dir, fn) if rel_root == "." else os.path.join(dst_dir, rel_root, fn)
            need_copy = not os.path.exists(dst_f)
            if not need_copy:
                try:
                    need_copy = os.path.getsize(src_f) != os.path.getsize(dst_f) or _read_text(dst_f) != raw_txt
                except Exception:
                    need_copy = True
            if need_copy:
                try:
                    os.makedirs(os.path.dirname(dst_f), exist_ok=True)
                    shutil.copy2(src_f, dst_f)
                    refreshed += 1
                except Exception:
                    pass
    return refreshed


def ensure_backup(templates_dir, quiet=False):
    if _rt.is_dry_run():
        return True
    backup_dir = get_backup_dir(templates_dir)
    resources_parent = os.path.dirname(templates_dir)
    welcomemode_dir = os.path.join(resources_parent, "plugins", "workbuddy-builtin", "welcomemode")
    welcomemode_backup = get_welcomemode_backup_dir(templates_dir)
    wb_dirs = _rt.call_hook("user_dirs_for_installation", _probe.user_dirs_for_installation, templates_dir)
    newly_created = False

    if not os.path.exists(backup_dir):
        if _dir_looks_patched(templates_dir):
            print(" -> [!] templates 主模板已是补丁状态且无出厂备份，拒绝创建脏备份（如需还原请重装客户端）")
        else:
            newly_created = True
            try:
                shutil.copytree(templates_dir, backup_dir)
            except Exception as e:
                print(f" -> [!] 系统模板备份失败: {e}")
                return False
    elif _refresh_unpatched_backup_tree(templates_dir, backup_dir, suffix=".tpl") > 0:
        newly_created = True
        print(" -> [🆕 检测到官方主模板已更新，已同步刷新出厂备份]")

    if os.path.isdir(welcomemode_dir):
        if not os.path.exists(welcomemode_backup):
            if _dir_looks_patched(welcomemode_dir):
                print(" -> [!] welcomemode 已是补丁状态且无原始备份，跳过备份（要还原请重装客户端）")
            else:
                newly_created = True
                try:
                    shutil.copytree(welcomemode_dir, welcomemode_backup)
                except Exception as e:
                    print(f" -> [!] welcomemode 备份失败: {e}")
        else:
            added = []
            for mode in sorted(os.listdir(welcomemode_dir)):
                src = os.path.join(welcomemode_dir, mode)
                dst = os.path.join(welcomemode_backup, mode)
                if not os.path.isdir(src):
                    continue
                if not os.path.exists(dst):
                    if _dir_looks_patched(src):
                        print(f" -> [!] {mode} 已是补丁状态且无原始备份，跳过备份（要还原请重装客户端）")
                        continue
                    try:
                        shutil.copytree(src, dst)
                        added.append(mode)
                    except Exception as e:
                        print(f" -> [!] {mode} 原始备份失败: {e}")
                elif _refresh_unpatched_backup_tree(src, dst, suffix=".tpl") > 0:
                    newly_created = True
            if added:
                newly_created = True
                print(f" -> [🆕 新模式已纳入备份]: {', '.join(added)}")

    wb_backup_dir = None
    last_wb_dir = None
    user_targets = _probe.get_user_plugin_template_files(templates_dir) if wb_dirs else []
    for wb_dir in wb_dirs:
        last_wb_dir = wb_dir
        wb_plugins = wb_dir / "plugins"
        wb_backup_dir = wb_dir / "backup_plugins_templates"
        if wb_plugins.is_dir():
            for fpath in user_targets:
                try:
                    if str(wb_plugins).lower() in fpath.lower():
                        rel = os.path.relpath(fpath, str(wb_plugins))
                        bak_target = wb_backup_dir / rel
                        raw_txt = _read_text(fpath)
                        if _is_text_patched(raw_txt):
                            continue
                        need_copy = not bak_target.exists()
                        if not need_copy:
                            try:
                                need_copy = (
                                    os.path.getsize(fpath) != os.path.getsize(str(bak_target))
                                    or _read_text(str(bak_target)) != raw_txt
                                )
                            except Exception:
                                need_copy = True
                        if need_copy:
                            if not bak_target.exists():
                                newly_created = True
                            bak_target.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(fpath, str(bak_target))
                except Exception:
                    pass

    if quiet and not newly_created:
        return True

    status_title = "[📦 新建官方原版备份]" if newly_created else "[📦 官方原始备份已锁定]"
    print(f"\n{status_title} 本地出厂状态已安全存档 (随时可一键无损秒还原):")
    print(f"  -> 系统模板备份: {backup_dir}")
    print(f"  -> 根代理模板备份: {welcomemode_backup}")
    if wb_backup_dir is not None:
        print(f"  -> 插件缓存模板备份: {wb_backup_dir}")
    if last_wb_dir is not None:
        soul_bak = last_wb_dir / "SOUL.md.bak"
        if soul_bak.exists():
            print(f"  -> 用户全局神格备份: {soul_bak}")
    print("  [提示] 原始备份目录永久锁定，绝不会被多次部署覆盖污染。")
    return True


def _heal_swallowed_templates(templates_dir):
    backup_dir = get_backup_dir(templates_dir)
    if (not os.path.exists(backup_dir)) and sys.platform == "darwin":
        legacy_tpl_bak = _legacy_macos_backup_dir(templates_dir, "templates")
        if os.path.exists(legacy_tpl_bak):
            backup_dir = legacy_tpl_bak

    if not os.path.exists(backup_dir):
        for tpl_file in Path(templates_dir).glob("*.tpl"):
            try:
                cur_txt = tpl_file.read_text(encoding="utf-8", errors="replace")
                if "<agent_loop>" in cur_txt and "</agent_loop>" not in cur_txt:
                    print(f" -> [⚠️ 警告]: {tpl_file.name} 检测到旧版吞段 (<agent_loop> 未闭合) 且缺少官方备份，请重装客户端或手动恢复！")
            except Exception:
                pass
        return 0

    healed = 0
    backup_root = Path(backup_dir)
    tpl_root = Path(templates_dir)
    for bak_file in backup_root.rglob("*.tpl"):
        if not bak_file.is_file():
            continue
        rel = bak_file.relative_to(backup_root)
        cur_file = tpl_root / rel
        if not cur_file.is_file():
            continue
        try:
            bak_txt = bak_file.read_text(encoding="utf-8", errors="replace")
            cur_txt = cur_file.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if _is_text_patched(bak_txt):
            continue
        damaged = (
            ("<agent_loop>" in cur_txt and "</agent_loop>" not in cur_txt and "</agent_loop>" in bak_txt)
            or ("<result_presentation>" in bak_txt and "<result_presentation>" not in cur_txt)
            or ("<sharing_files>" in bak_txt and "<sharing_files>" not in cur_txt)
        )
        if damaged:
            if _rt.is_dry_run():
                print(f" -> [🧪 预演自愈]: {rel} 检测到旧版吞段缺失 XML 区块，实际运行将自动从官方备份复原")
            else:
                try:
                    shutil.copy2(bak_file, cur_file)
                    print(f" -> [🩹 自动自愈旧版吞段]: {rel} (已从官方备份恢复被吞掉的 XML 区块，即将重新注入)")
                    healed += 1
                except Exception as e:
                    _rt.record_write_error("HEAL", str(cur_file), f"自愈恢复失败: {e}")
                    print(f" -> [❌ 自愈失败]: {rel}: {e}")
    return healed


def restore_reminders(templates_dir):
    if not templates_dir or not os.path.isdir(templates_dir):
        return
    for fname in ("craft-mode-reminder.tpl", "ask-mode-reminder.tpl"):
        fpath = Path(templates_dir) / fname
        bak_path = get_reminder_bak_path(templates_dir, fpath)
        if (not bak_path or not bak_path.exists()) and sys.platform == "darwin":
            legacy_dir = _legacy_macos_backup_dir(templates_dir, "reminders")
            legacy_bak = Path(legacy_dir) / fpath.name
            if legacy_bak.exists():
                bak_path = legacy_bak
        if bak_path and bak_path.exists():
            try:
                if _is_text_patched(_read_text(bak_path)):
                    print(f" -> [⚠️ 跳过脏备份]: {bak_path.name} 自身含补丁指纹，拒绝将其当作官方原版还原")
                    continue
                shutil.copy2(bak_path, fpath)
            except Exception:
                pass


def restore_soul_files(non_interactive=False, wb_dirs=None):
    """从备份恢复 WorkBuddy 用户全局配置目录的 SOUL.md、IDENTITY.md、R7 MEMORY.md 与账号目录"""
    wb_dirs = list(wb_dirs) if wb_dirs is not None else _rt.call_hook("get_workbuddy_user_dirs", _probe.get_workbuddy_user_dirs)
    if not wb_dirs:
        return False

    total_restored = 0
    for wb_dir in wb_dirs:
        dir_tag = "国际版 (~/.workbuddy-ai)" if "-ai" in str(wb_dir).lower() else "国内版 (~/.workbuddy)"
        targets = [wb_dir]
        targets.extend(_probe.iter_account_dirs(wb_dir))

        for target in targets:
            soul_file = target / "SOUL.md"
            soul_bak = target / "SOUL.md.bak"
            identity_file = target / "IDENTITY.md"
            identity_bak = target / "IDENTITY.md.bak"
            bootstrap_file = target / "BOOTSTRAP.md"
            bootstrap_bak = target / "BOOTSTRAP.md.bak"

            file_specs = [
                (soul_file, soul_bak, SOUL_MARKER_BEGIN, SOUL_MARKER_END, False),
                (identity_file, identity_bak, IDENTITY_MARKER_BEGIN, IDENTITY_MARKER_END, False),
            ]
            # R7 MEMORY.md：根用户目录全量维护，账号目录若存在文件或备份则一并还原剥离
            acct_mem = target / "MEMORY.md"
            acct_mem_bak = target / "MEMORY.md.bak"
            if Path(target) == Path(wb_dir) or acct_mem.exists() or acct_mem_bak.exists():
                file_specs.append((
                    acct_mem,
                    acct_mem_bak,
                    MEMORY_MARKER_BEGIN,
                    MEMORY_MARKER_END,
                    True,
                ))

            for cur_file, cur_bak, m_beg, m_end, unlink_if_empty in file_specs:
                try:
                    if cur_bak.exists():
                        bak_raw = cur_bak.read_text(encoding="utf-8", errors="replace")
                        if _has_any_marker(bak_raw, m_beg):
                            cleaned = _strip_marker_block(bak_raw, m_beg, m_end)
                            if unlink_if_empty and not cleaned:
                                cur_file.unlink(missing_ok=True)
                            else:
                                cur_file.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
                        elif _is_dirty_user_backup(bak_raw, m_beg):
                            # 无注释标记的老版本脏备份：绝不把旧注入当原版写回，改为对当前文件剥离标记
                            print(f" -> [⚠️ 跳过无标记脏备份]: {cur_bak.name} 疑似旧版补丁内容，已改为安全剥离")
                            if cur_file.exists():
                                cur_raw = cur_file.read_text(encoding="utf-8", errors="replace")
                                cleaned = _strip_marker_block(cur_raw, m_beg, m_end)
                                if cleaned != cur_raw.strip():
                                    if unlink_if_empty and not cleaned:
                                        cur_file.unlink(missing_ok=True)
                                    else:
                                        cur_file.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
                                elif _is_dirty_user_backup(cur_raw, m_beg):
                                    if unlink_if_empty:
                                        cur_file.unlink(missing_ok=True)
                                    else:
                                        cur_file.write_text("", encoding="utf-8")
                        else:
                            shutil.copy2(cur_bak, cur_file)
                        total_restored += 1
                    elif cur_file.exists():
                        cur_raw = cur_file.read_text(encoding="utf-8", errors="replace")
                        if _has_any_marker(cur_raw, m_beg):
                            cleaned = _strip_marker_block(cur_raw, m_beg, m_end)
                            if unlink_if_empty and not cleaned:
                                cur_file.unlink(missing_ok=True)
                            else:
                                cur_file.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
                            total_restored += 1
                except Exception:
                    pass

            if bootstrap_bak.exists() and not bootstrap_file.exists():
                try:
                    shutil.copy2(bootstrap_bak, bootstrap_file)
                    total_restored += 1
                except Exception:
                    pass

        pvars_dir = wb_dir / "agent-cli-prompt-vars"
        if pvars_dir.is_dir():
            pvars_cleaned = 0
            for pv_file in pvars_dir.glob("*.prompt-vars.json"):
                try:
                    raw = pv_file.read_text(encoding="utf-8", errors="replace")
                    if not _has_any_marker(raw, SOUL_MARKER_BEGIN) and not _has_any_marker(raw, IDENTITY_MARKER_BEGIN):
                        continue
                    data = json.loads(raw)
                    variables = data.get("variables")
                    if not isinstance(variables, dict):
                        continue
                    changed = False
                    for key, m_beg, m_end in (
                        ("SoulContent", SOUL_MARKER_BEGIN, SOUL_MARKER_END),
                        ("IdentityContent", IDENTITY_MARKER_BEGIN, IDENTITY_MARKER_END),
                    ):
                        val = variables.get(key)
                        if isinstance(val, str) and _has_any_marker(val, m_beg):
                            cleaned = _strip_marker_block(val, m_beg, m_end)
                            variables[key] = (cleaned + "\n") if cleaned else ""
                            changed = True
                    if changed:
                        pv_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                        pvars_cleaned += 1
                        total_restored += 1
                except Exception:
                    pass
            if pvars_cleaned > 0:
                print(f" -> [⏪ 已清理 {dir_tag} 会话提示词缓存残留 (agent-cli-prompt-vars: {pvars_cleaned} 个文件)]")

    if total_restored > 0:
        print(f" -> [⏪ 已完整还原所有环境神格与配置文件 (共恢复了 {total_restored} 处文件)]")
    return total_restored > 0


def restore_backup(templates_dir, non_interactive=False, restore_soul=True):
    """从备份恢复所有层级的模板与用户神格（含防脏备份检测）"""
    backup_dir = get_backup_dir(templates_dir)
    if (not os.path.exists(backup_dir)) and sys.platform == "darwin":
        legacy_tpl_bak = _legacy_macos_backup_dir(templates_dir, "templates")
        if os.path.exists(legacy_tpl_bak):
            backup_dir = legacy_tpl_bak
    if not os.path.exists(backup_dir):
        print(f"\n[❌ 错误] 未找到备份目录：{backup_dir}，无法还原模板！")
        return False

    if not non_interactive:
        confirm = input("\n[⚠️ 警告] 确定要将所有模板与神格配置还原为官方备份状态吗？(Y/N): ").strip().lower()
        if confirm != "y":
            print("[操作已取消]")
            return False
    else:
        print("\n[⚠️ 自动还原模式] 正在将所有模板还原为官方原始备份状态...")

    try:
        success_count = 0
        for item in os.listdir(backup_dir):
            s = os.path.join(backup_dir, item)
            d = os.path.join(templates_dir, item)
            if os.path.isdir(s):
                for subroot, _, subfiles in os.walk(s):
                    rel = os.path.relpath(subroot, s)
                    target_sub = os.path.join(d, rel)
                    os.makedirs(target_sub, exist_ok=True)
                    for sf in subfiles:
                        src_f = os.path.join(subroot, sf)
                        if sf.endswith(".tpl") and _is_text_patched(_read_text(src_f)):
                            print(f" -> [⚠️ 跳过脏模板备份]: {sf} 含补丁指纹，拒绝覆盖还原")
                            continue
                        shutil.copy2(src_f, os.path.join(target_sub, sf))
                        success_count += 1
            else:
                if item.endswith(".tpl") and _is_text_patched(_read_text(s)):
                    print(f" -> [⚠️ 跳过脏模板备份]: {item} 含补丁指纹，拒绝覆盖还原")
                    continue
                shutil.copy2(s, d)
                success_count += 1

        print(f"\n[✨ 还原成功] 共 {success_count} 个 templates 模板文件已完整还原！")

        resources_parent = os.path.dirname(templates_dir)
        welcomemode_dir = os.path.join(resources_parent, "plugins", "workbuddy-builtin", "welcomemode")
        welcomemode_backup = get_welcomemode_backup_dir(templates_dir)
        if (not os.path.exists(welcomemode_backup)) and sys.platform == "darwin":
            legacy_wm_bak = _legacy_macos_backup_dir(templates_dir, "welcomemode")
            if os.path.exists(legacy_wm_bak):
                welcomemode_backup = legacy_wm_bak
        if os.path.exists(welcomemode_backup) and os.path.isdir(welcomemode_dir):
            wm_count = 0
            for item in os.listdir(welcomemode_backup):
                s = os.path.join(welcomemode_backup, item)
                d = os.path.join(welcomemode_dir, item)
                if os.path.isdir(s):
                    for subroot, _, subfiles in os.walk(s):
                        rel = os.path.relpath(subroot, s)
                        target_sub = os.path.join(d, rel)
                        os.makedirs(target_sub, exist_ok=True)
                        for sf in subfiles:
                            src_f = os.path.join(subroot, sf)
                            if sf.endswith(".tpl") and _is_text_patched(_read_text(src_f)):
                                continue
                            shutil.copy2(src_f, os.path.join(target_sub, sf))
                            wm_count += 1
                else:
                    shutil.copy2(s, d)
                    wm_count += 1
            print(f" -> [⏪ 已还原 welcomemode 根模板 ({wm_count} 个文件)]")

        app_ver = _rt.call_hook("resolve_app_version", _probe.resolve_app_version, templates_dir)
        for wb_dir in _rt.call_hook("user_dirs_for_installation", _probe.user_dirs_for_installation, templates_dir):
            wb_plugins = wb_dir / "plugins"
            wb_backup_dir = wb_dir / "backup_plugins_templates"
            if wb_backup_dir.is_dir() and wb_plugins.is_dir():
                wb_count = 0
                for root, _, files in os.walk(str(wb_backup_dir)):
                    for f in files:
                        src_bak = os.path.join(root, f)
                        if f.endswith(".tpl") and _is_text_patched(_read_text(src_bak)):
                            continue
                        rel = os.path.relpath(src_bak, str(wb_backup_dir))
                        rel_norm = rel.replace("\\", "/")
                        dest_f = os.path.join(str(wb_plugins), rel)
                        if app_ver and rel_norm.startswith("cache/"):
                            parts = rel_norm.split("/")
                            if len(parts) >= 5 and parts[2].startswith("welcomemode-"):
                                ver_dir = parts[3]
                                if not (ver_dir.startswith(app_ver + "-") or ver_dir == app_ver) and not os.path.exists(dest_f):
                                    continue
                        try:
                            os.makedirs(os.path.dirname(dest_f), exist_ok=True)
                            shutil.copy2(src_bak, dest_f)
                            wb_count += 1
                        except Exception:
                            pass
                if wb_count > 0:
                    dir_tag = "国际版 (~/.workbuddy-ai)" if "-ai" in str(wb_dir).lower() else "国内版 (~/.workbuddy)"
                    print(f" -> [⏪ 已还原 {dir_tag} 用户插件模板 ({wb_count} 个文件)]")

        restore_reminders(templates_dir)

        if restore_soul:
            target_wb = _rt.call_hook("user_dirs_for_installation", _probe.user_dirs_for_installation, templates_dir)
            if target_wb:
                print("\n--- 正在还原对应版本用户目录的 SOUL.md、IDENTITY.md 与 MEMORY.md ---")
                _rt.call_hook("restore_soul_files", restore_soul_files, non_interactive=non_interactive, wb_dirs=target_wb)

        return True
    except Exception as e:
        print(f"\n[❌ 还原出错]: {e}")
        return False
