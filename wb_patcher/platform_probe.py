# -*- coding: utf-8 -*-
"""跨平台路径安全工具、安装目录全盘探测、用户目录与运行进程/会话探测。

同时供 `batch_patch_prompts.py` 与 `workbuddy_full_diagnose.py` 复用，消除跨文件重复代码。
"""

import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import runtime as _rt

CONFIG_FILE_NAME = "patcher_config.json"
BUFFER_FILE_NAME = "custom_input.txt"

# SCRIPT_DIR：项目根目录（wb_patcher 的上级目录），保证零硬编码可整体拷贝迁移
SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUFFER_FILE_PATH = os.path.join(SCRIPT_DIR, BUFFER_FILE_NAME)

CN_EXE_NAMES = ("WorkBuddy.exe", "WorkBuddy-app.exe")
AI_EXE_NAMES = (
    "WorkBuddyAI.exe",
    "WorkBuddy AI.exe",
    "WorkBuddyAI-app.exe",
    "WorkBuddy AI-app.exe",
)
ALL_EXE_NAMES = CN_EXE_NAMES + AI_EXE_NAMES


def _safe_is_dir(p):
    """安全判断目录是否存在，吞掉 WinError 5 拒绝访问 / 设备未就绪等 OSError"""
    try:
        return p.is_dir() if hasattr(p, "is_dir") else os.path.isdir(p)
    except OSError:
        return False


def _safe_is_file(p):
    """安全判断文件是否存在，吞掉 WinError 5 / OSError"""
    try:
        return p.is_file() if hasattr(p, "is_file") else os.path.isfile(p)
    except OSError:
        return False


def _safe_exists(p):
    """安全判断路径是否存在，吞掉 WinError 5 / OSError"""
    try:
        return p.exists() if hasattr(p, "exists") else os.path.exists(p)
    except OSError:
        return False


def _safe_iterdir(p):
    """安全枚举目录项，遇到拒绝访问目录直接返回空列表"""
    try:
        return list(Path(p).iterdir())
    except OSError:
        return []


def _safe_resolve(p):
    """安全 resolve，遇到权限或符号链接错误时退回原 Path"""
    try:
        return Path(p).resolve()
    except OSError:
        return Path(p)


def get_state_dir():
    """运行时状态目录（配置记忆 / 校验报告），落在用户级标准位置以保证项目目录零本机状态。"""
    try:
        sandbox = os.environ.get("WB_PATCHER_HOME")
        if sandbox and os.path.isdir(sandbox):
            p = os.path.join(sandbox, ".patcher_state")
            os.makedirs(p, exist_ok=True)
            return p
        if sys.platform == "win32":
            base = os.environ.get("LOCALAPPDATA") or os.path.join(
                os.path.expanduser("~"), "AppData", "Local"
            )
            p = os.path.join(base, "WorkBuddyPatcher")
        elif sys.platform == "darwin":
            p = os.path.join(
                os.path.expanduser("~"), "Library", "Application Support", "WorkBuddyPatcher"
            )
        else:
            base = os.environ.get("XDG_STATE_HOME") or os.path.join(
                os.path.expanduser("~"), ".local", "state"
            )
            p = os.path.join(base, "workbuddy-patcher")
        os.makedirs(p, exist_ok=True)
        return p
    except Exception:
        return SCRIPT_DIR


STATE_DIR = get_state_dir()
CONFIG_FILE_PATH = os.path.join(STATE_DIR, CONFIG_FILE_NAME)
LEGACY_CONFIG_FILE_PATH = os.path.join(SCRIPT_DIR, CONFIG_FILE_NAME)


def safe_relpath(path, base):
    """跨盘符安全的相对路径格式化 (Windows 防 ValueError)"""
    try:
        return os.path.relpath(path, base)
    except Exception:
        return os.path.normpath(path)


def _version_sort_key(name):
    """用于将 versions/5.12.1 等版本号目录按语义版本倒序排列。"""
    parts = []
    for tok in re.split(r"([0-9]+)", str(name)):
        if tok.isdigit():
            parts.append((0, int(tok), ""))
        elif tok:
            parts.append((1, 0, tok.lower()))
    return tuple(parts)


def _iter_versioned_dirs(base_dir):
    """枚举 <base_dir>/versions/<ver> 目录（按版本号从新到旧）。"""
    vdir = os.path.join(str(base_dir), "versions")
    if not _safe_is_dir(vdir):
        return []
    out = []
    try:
        entries = sorted(
            os.scandir(vdir),
            key=lambda e: _version_sort_key(e.name),
            reverse=True,
        )
        for ent in entries:
            if _safe_is_dir(ent):
                out.append(ent.path)
    except Exception:
        pass
    return out


def is_valid_templates_dir(path):
    """严格校验一个目录是否包含 WorkBuddy 的核心 .tpl 模板文件"""
    if not path or not os.path.isdir(path):
        return False
    try:
        tpl_files = [f for f in os.listdir(path) if f.endswith(".tpl")]
        has_wb_prompt = any(
            f.lower().startswith("workbuddy-") and "prompt" in f.lower() for f in tpl_files
        )
        return len(tpl_files) >= 5 and has_wb_prompt
    except Exception:
        return False


def _resolve_install_root_from_templates(templates_dir):
    """从 templates 目录向上回溯定位安装根目录（Windows 安装目录或 macOS .app）"""
    if not templates_dir:
        return None
    p = _safe_resolve(templates_dir)
    for parent in p.parents:
        if parent.suffix.lower() == ".app":
            return parent
        if _safe_is_dir(parent / "resources" / "app.asar.unpacked"):
            return parent
    return None


def get_edition_label_for_root(root, fallback_path=""):
    """结合安装根目录真实二进制/清单与路径特征识别国内版与国际版 (WorkBuddy AI)"""
    if root and _safe_is_dir(root):
        root_p = Path(root)
        roots_to_check = [root_p]
        if root_p.parent and root_p.parent.name.lower() == "versions" and root_p.parent.parent:
            roots_to_check.append(root_p.parent.parent)
        for r in roots_to_check:
            for ai_exe in AI_EXE_NAMES:
                if _safe_is_file(r / ai_exe):
                    return "国际版 (WorkBuddy AI)"
        for r in roots_to_check:
            for cn_exe in CN_EXE_NAMES:
                if _safe_is_file(r / cn_exe):
                    return "国内版 (WorkBuddy)"

        plist_path = root_p / "Contents" / "Info.plist"
        if _safe_is_file(plist_path):
            try:
                import plistlib
                with plist_path.open("rb") as pf:
                    info = plistlib.load(pf)
                meta = " ".join(
                    str(info.get(k, ""))
                    for k in ("CFBundleIdentifier", "CFBundleName", "CFBundleDisplayName", "CFBundleExecutable")
                ).lower()
                if "workbuddyai" in meta or "workbuddy ai" in meta or "workbuddy-ai" in meta:
                    return "国际版 (WorkBuddy AI)"
                if "workbuddy" in meta:
                    return "国内版 (WorkBuddy)"
            except Exception:
                pass

        for meta_file in (
            root_p / "resources" / "install-manifest.json",
            root_p / "resources" / "app.asar.unpacked" / "package.json",
            root_p / "Contents" / "Resources" / "app.asar.unpacked" / "package.json",
        ):
            if _safe_is_file(meta_file):
                try:
                    data = json.loads(meta_file.read_text(encoding="utf-8", errors="replace"))
                    meta = " ".join(
                        str(data.get(k, ""))
                        for k in ("productName", "name", "appName", "dataFolderName", "appId")
                    ).lower()
                    if "workbuddyai" in meta or "workbuddy ai" in meta or "workbuddy-ai" in meta:
                        return "国际版 (WorkBuddy AI)"
                    if "workbuddy" in meta:
                        return "国内版 (WorkBuddy)"
                except Exception:
                    pass

    p_lower = str(fallback_path or root or "").lower()
    if "workbuddyai" in p_lower or "workbuddy ai" in p_lower or "workbuddy-ai" in p_lower:
        return "国际版 (WorkBuddy AI)"
    return "国内版 (WorkBuddy)"


def get_installation_label(templates_dir):
    if not templates_dir:
        return "未知版本"
    root = _resolve_install_root_from_templates(templates_dir)
    return get_edition_label_for_root(root, fallback_path=templates_dir)


def get_macos_app_bundle(templates_dir):
    """从 templates 目录反推 .app 包根路径（仅 macOS）"""
    if sys.platform != "darwin":
        return None
    try:
        p = Path(templates_dir).resolve()
        for parent in p.parents:
            if parent.suffix == ".app":
                return parent
    except Exception:
        pass
    return None


def get_workbuddy_user_dirs(allow_fallback=True):
    """获取所有存在的 WorkBuddy 用户全局配置目录（国内版 ~/.workbuddy、国际版 ~/.workbuddy-ai 等）"""
    test_home = os.environ.get("WB_PATCHER_HOME")
    if test_home and os.path.isdir(test_home):
        cand = [Path(test_home) / ".workbuddy", Path(test_home) / ".workbuddy-ai"]
        found = [d for d in cand if d.is_dir()]
        if found:
            return found
        return [Path(test_home) / ".workbuddy"] if allow_fallback else []

    home = Path.home()
    appdata = os.environ.get("APPDATA")
    candidates = []
    strict_cfg = (os.environ.get("WORKBUDDY_STRICT_CONFIG_DIR") or "").strip() == "1"
    cfg_dir_override = (os.environ.get("WORKBUDDY_CONFIG_DIR") or "").strip()
    if strict_cfg and cfg_dir_override:
        p = Path(cfg_dir_override)
        return [p] if _safe_is_dir(p) else ([] if not allow_fallback else [p])
    for env_key in ("WORKBUDDY_CONFIG_DIR", "CODEBUDDY_CONFIG_DIR"):
        env_dir = (os.environ.get(env_key) or "").strip()
        if env_dir:
            candidates.append(Path(env_dir))
    custom_folder = (os.environ.get("WORKBUDDY_DATA_FOLDER_NAME") or "").strip()
    if custom_folder:
        candidates.append(home / custom_folder)
    candidates.extend([home / ".workbuddy", home / ".workbuddy-ai"])
    if appdata:
        candidates.extend([Path(appdata) / ".workbuddy", Path(appdata) / ".workbuddy-ai"])

    if sys.platform == "win32":
        for drv_c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            u_root = Path(f"{drv_c}:\\") / "Users"
            if not _safe_is_dir(u_root):
                continue
            for u_sub in _safe_iterdir(u_root):
                if _safe_is_dir(u_sub):
                    candidates.append(u_sub / ".workbuddy")
                    candidates.append(u_sub / ".workbuddy-ai")
    elif sys.platform == "darwin":
        u_root = Path("/Users")
        if _safe_is_dir(u_root):
            for u_sub in _safe_iterdir(u_root):
                if _safe_is_dir(u_sub):
                    candidates.append(u_sub / ".workbuddy")
                    candidates.append(u_sub / ".workbuddy-ai")

    found = []
    seen = set()
    for d in candidates:
        try:
            if _safe_is_dir(d):
                resolved = str(d.resolve()).lower()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(d)
        except Exception:
            pass
    if not found:
        return [home / ".workbuddy"] if allow_fallback else []
    return found


def user_dirs_for_installation(templates_dir):
    """严格隔离国内版与国际版用户目录，防止纯国际版未登录时错写 ~/.workbuddy。"""
    all_dirs = _rt.call_hook("get_workbuddy_user_dirs", get_workbuddy_user_dirs, allow_fallback=False)
    lbl = _rt.call_hook("get_installation_label", get_installation_label, templates_dir)
    intl = "国际版" in lbl

    def is_intl_dir(d):
        return "workbuddy-ai" in str(d).lower()

    return [d for d in all_dirs if is_intl_dir(d) == intl]


def collect_scoped_user_dirs(target_dirs):
    """汇总一组安装目录对应的用户配置目录（去重并保持顺序，严格按安装版本隔离）"""
    scoped = []
    seen = set()
    for tdir in target_dirs or []:
        for wb in _rt.call_hook("user_dirs_for_installation", user_dirs_for_installation, tdir):
            k = str(wb).lower()
            if k not in seen:
                seen.add(k)
                scoped.append(wb)
    return scoped


def iter_account_dirs(wb_dir):
    """枚举账号级工作区目录：同时覆盖个人版 user-<uid>-personal 与企业/团队版"""
    wb_path = Path(wb_dir)
    if not _safe_is_dir(wb_path):
        return []
    out = []
    try:
        candidates = sorted(wb_path.glob("user-*"))
    except OSError:
        return []
    for d in candidates:
        if not _safe_is_dir(d):
            continue
        if d.name.endswith("-personal") or any(
            _safe_exists(d / marker) for marker in ("SOUL.md", "IDENTITY.md", "USER.md", "workspace-state.json")
        ):
            out.append(d)
    return out


def get_workbuddy_user_dir():
    dirs = _rt.call_hook("get_workbuddy_user_dirs", get_workbuddy_user_dirs)
    return dirs[0]


def _read_config_file(path):
    try:
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        dirs = data.get("templates_dirs", [])
        if not dirs and "templates_dir" in data:
            dirs = [data["templates_dir"]]
        valid = []
        for d in dirs:
            if is_valid_templates_dir(d) and d not in valid:
                valid.append(d)
        return valid
    except Exception:
        return []


def save_templates_dirs(templates_dirs):
    try:
        if isinstance(templates_dirs, str):
            templates_dirs = [templates_dirs]
        data = {
            "templates_dirs": templates_dirs,
            "templates_dir": templates_dirs[0] if templates_dirs else "",
        }
        with open(CONFIG_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def save_templates_dir(templates_dir):
    _rt.call_hook("save_templates_dirs", save_templates_dirs, [templates_dir])


def load_saved_templates_dirs():
    dirs = _read_config_file(CONFIG_FILE_PATH)
    if dirs:
        return dirs
    legacy = _read_config_file(LEGACY_CONFIG_FILE_PATH)
    if legacy:
        _rt.call_hook("save_templates_dirs", save_templates_dirs, legacy)
        try:
            os.remove(LEGACY_CONFIG_FILE_PATH)
            print(f"[i] 已将配置文件迁移到用户目录并清理项目内的旧文件: {CONFIG_FILE_PATH}")
        except Exception:
            pass
        return legacy
    return []


def load_saved_templates_dir():
    dirs = load_saved_templates_dirs()
    return dirs[0] if dirs else None


def resolve_to_templates_dir(input_path):
    """通用自适应路径归一化函数：从快捷方式/.exe/安装根/versions/<ver>定位到 templates 目录"""
    if not input_path:
        return None
    path = str(input_path).strip().strip("'\"").strip()
    if not path:
        return None

    if path.lower().endswith(".lnk") and os.path.isfile(path):
        try:
            import win32com.client
            shell = win32com.client.Dispatch("WScript.Shell")
            target = shell.CreateShortCut(path).TargetPath
            if target and os.path.exists(target):
                path = target
        except Exception:
            try:
                env_ps = os.environ.copy()
                env_ps["WB_LNK_PATH"] = path
                ps_cmd = "(New-Object -ComObject WScript.Shell).CreateShortcut($env:WB_LNK_PATH).TargetPath"
                res = subprocess.check_output(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                    text=True, errors="replace", timeout=4, env=env_ps,
                ).strip()
                if res and os.path.exists(res):
                    path = res
            except Exception:
                pass

    if path.endswith(".app") or os.path.basename(path).endswith(".app"):
        for cand in (
            os.path.join(path, "Contents", "Resources", "app.asar.unpacked", "resources", "templates"),
            os.path.join(path, "Contents", "Resources", "templates"),
        ):
            if is_valid_templates_dir(cand):
                return os.path.abspath(cand)

    if os.path.isfile(path):
        if ".app" in path:
            app_root = path.split(".app")[0] + ".app"
            cand = os.path.join(app_root, "Contents", "Resources", "app.asar.unpacked", "resources", "templates")
            if is_valid_templates_dir(cand):
                return os.path.abspath(cand)
        path = os.path.dirname(path)

    if is_valid_templates_dir(path):
        return os.path.abspath(path)

    candidate_subdirs = [
        os.path.join(path, "resources", "app.asar.unpacked", "resources", "templates"),
        os.path.join(path, "app.asar.unpacked", "resources", "templates"),
        os.path.join(path, "resources", "templates"),
        os.path.join(path, "templates"),
        os.path.abspath(os.path.join(path, "..", "..", "templates")),
    ]
    for v_sub in _iter_versioned_dirs(path):
        candidate_subdirs.extend([
            os.path.join(v_sub, "resources", "app.asar.unpacked", "resources", "templates"),
            os.path.join(v_sub, "app.asar.unpacked", "resources", "templates"),
            os.path.join(v_sub, "resources", "templates"),
            os.path.join(v_sub, "templates"),
        ])
    for cand in candidate_subdirs:
        if is_valid_templates_dir(cand):
            return os.path.abspath(cand)

    try:
        for root, dirs, _ in os.walk(path):
            depth = os.path.relpath(root, path).count(os.sep)
            if depth > 5:
                dirs.clear()
                continue
            if os.path.basename(root).lower() == "templates" and is_valid_templates_dir(root):
                return os.path.abspath(root)
    except Exception:
        pass
    return None


def resolve_all_templates_dirs_from_input(input_path):
    """将用户输入路径/快捷方式解析为有效 templates 目录列表（兼容 5.12 多版本展开）"""
    if not input_path:
        return []
    raw = str(input_path).strip().strip("'\"").strip()
    if not raw:
        return []

    base = raw
    if base.lower().endswith(".lnk") and os.path.isfile(base):
        resolved_lnk = resolve_to_templates_dir(base)
        if resolved_lnk:
            rp = _resolve_install_root_from_templates(resolved_lnk)
            if rp and rp.parent and rp.parent.name.lower() == "versions":
                base = str(rp.parent.parent)
            else:
                return [resolved_lnk]
    elif os.path.isfile(base):
        base = os.path.dirname(base)

    if os.path.isdir(base) and os.path.isdir(os.path.join(base, "versions")):
        out = []
        seen_k = set()
        direct_tpl = os.path.join(base, "resources", "app.asar.unpacked", "resources", "templates")
        if is_valid_templates_dir(direct_tpl):
            ap = os.path.abspath(direct_tpl)
            seen_k.add(ap.lower())
            out.append(ap)
        for v_sub in _iter_versioned_dirs(base):
            vr = resolve_to_templates_dir(v_sub)
            if vr and is_valid_templates_dir(vr):
                ap = os.path.abspath(vr)
                if ap.lower() not in seen_k:
                    seen_k.add(ap.lower())
                    out.append(ap)
        if out:
            return out

    resolved = resolve_to_templates_dir(raw)
    if resolved and is_valid_templates_dir(resolved):
        return [resolved]
    return []


def find_all_templates_dirs():
    """全自动并发探测系统内所有已安装的 WorkBuddy 国内版/国际版/macOS 版本"""
    found = []
    seen = set()
    rejected = []

    def is_real_installation(tdir):
        try:
            probe = str(Path(tdir)).replace("\\", "/")
            if re.search(r"\.app/Contents/", probe, re.IGNORECASE):
                return True
            cur = Path(tdir).parent
            for _ in range(6):
                for sub in ("resources", "Resources"):
                    if (cur / sub / "install-manifest.json").is_file():
                        return True
                    if (cur / sub / "app.asar").is_file():
                        for exe in ALL_EXE_NAMES:
                            if (cur / exe).is_file():
                                return True
                if cur.name.lower() == "contents" and cur.parent.suffix.lower() == ".app":
                    return True
                if cur.parent == cur:
                    break
                cur = cur.parent
            return False
        except Exception:
            return False

    def _register_resolved(resolved):
        if not resolved:
            return
        key = resolved.lower()
        if key in seen:
            return
        seen.add(key)
        if not is_real_installation(resolved):
            rejected.append(resolved)
            return
        found.append(resolved)

    def add_candidate(cand):
        resolved = resolve_to_templates_dir(cand)
        if not resolved:
            return
        _register_resolved(resolved)
        root_p = _resolve_install_root_from_templates(resolved)
        if root_p and root_p.parent and root_p.parent.name.lower() == "versions":
            for v_sub in _iter_versioned_dirs(str(root_p.parent.parent)):
                _register_resolved(resolve_to_templates_dir(v_sub))

    for saved in load_saved_templates_dirs():
        add_candidate(saved)

    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["pgrep", "-fl", r"/WorkBuddy[^/]*\.app/Contents/"],
                text=True, errors="replace", timeout=3,
            )
            for line in out.splitlines():
                m_app = re.search(r"(/.*?/WorkBuddy[^/]*\.app)/Contents/", line)
                if m_app:
                    add_candidate(m_app.group(1))
        except Exception:
            pass
    else:
        try:
            tl_out = subprocess.check_output(
                ["tasklist", "/FO", "CSV", "/NH"], text=True, errors="replace", timeout=4
            ).lower()
        except Exception:
            tl_out = "workbuddy"
        if "workbuddy" in tl_out:
            try:
                ps_cmd = (
                    "Get-Process -Name '*WorkBuddy*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path; "
                    "Get-CimInstance Win32_Process -OperationTimeoutSec 3 -Filter \"Name LIKE '%WorkBuddy%'\" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty ExecutablePath"
                )
                output = subprocess.check_output(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                    text=True, errors="replace", timeout=5,
                )
                for line in output.splitlines():
                    exe_path = line.strip()
                    if exe_path and os.path.exists(exe_path):
                        add_candidate(exe_path)
            except Exception:
                pass

    if sys.platform != "darwin":
        try:
            import winreg
            user_sids = []
            try:
                with winreg.OpenKey(winreg.HKEY_USERS, "") as ku:
                    for idx_u in range(winreg.QueryInfoKey(ku)[0]):
                        sid = winreg.EnumKey(ku, idx_u)
                        if len(sid) > 8 and not sid.endswith("_Classes"):
                            user_sids.append(sid)
            except Exception:
                pass

            registry_roots = [
                (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            ] + [
                (winreg.HKEY_USERS, rf"{sid}\Software\Microsoft\Windows\CurrentVersion\Uninstall")
                for sid in user_sids
            ]

            for root, subkey in registry_roots:
                try:
                    with winreg.OpenKey(root, subkey) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                app_sub = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, app_sub) as app_key:
                                    vals = {}
                                    for j in range(winreg.QueryInfoKey(app_key)[1]):
                                        vn, vv, _ = winreg.EnumValue(app_key, j)
                                        vals[vn] = str(vv)
                                    blob = " ".join([
                                        app_sub,
                                        vals.get("DisplayName", ""),
                                        vals.get("InstallLocation", ""),
                                        vals.get("DisplayIcon", ""),
                                    ]).lower()
                                    if "workbuddy" in blob:
                                        for loc_field in ("InstallLocation", "DisplayIcon", "UninstallString"):
                                            loc_s = vals.get(loc_field, "").strip()
                                            if not loc_s:
                                                continue
                                            if '"' in loc_s:
                                                clean_loc = loc_s.split('"')[1]
                                            else:
                                                clean_loc = loc_s.split(",")[0].strip()
                                                m_exe = re.match(r"^(.+?\.exe)\b", clean_loc, re.IGNORECASE)
                                                if m_exe:
                                                    clean_loc = m_exe.group(1)
                                            if clean_loc and os.path.exists(clean_loc):
                                                add_candidate(clean_loc)
                            except Exception:
                                pass
                except Exception:
                    pass

            trace_subkeys = (
                r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Compatibility Assistant\Store",
                r"Software\Windows\CurrentVersion\Explorer\FeatureUsage\AppSwitched",
                r"Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\MuiCache",
            )
            trace_roots = [(winreg.HKEY_CURRENT_USER, s) for s in trace_subkeys] + [
                (winreg.HKEY_USERS, rf"{sid}\{s}") for sid in user_sids for s in trace_subkeys
            ]
            seen_trace = set()
            for root, subkey in trace_roots:
                try:
                    with winreg.OpenKey(root, subkey) as tk:
                        for j in range(winreg.QueryInfoKey(tk)[1]):
                            try:
                                vn, vv, _ = winreg.EnumValue(tk, j)
                                for raw_s in (vn, vv if isinstance(vv, str) else ""):
                                    if not raw_s or "workbuddy" not in raw_s.lower():
                                        continue
                                    s = raw_s.strip().strip('"')
                                    for suf in (".FriendlyAppName", ".ApplicationCompany"):
                                        if s.endswith(suf):
                                            s = s[:-len(suf)]
                                    m_exe = re.search(r"([A-Za-z]:\\[^\"<>|*?\r\n]+?\.exe)", s, re.IGNORECASE)
                                    if not m_exe:
                                        continue
                                    exe_p = m_exe.group(1)
                                    low_p = exe_p.lower()
                                    if low_p in seen_trace:
                                        continue
                                    seen_trace.add(low_p)
                                    bname = os.path.basename(low_p)
                                    if any(skip in low_p for skip in ("\\temp\\", "setup", "installer", "launcher")):
                                        continue
                                    if "workbuddy" in bname or "app.asar.unpacked" in low_p:
                                        if os.path.isfile(exe_p):
                                            exe_dir = os.path.dirname(exe_p)
                                            direct_tpl = os.path.join(
                                                exe_dir, "resources", "app.asar.unpacked", "resources", "templates"
                                            )
                                            add_candidate(direct_tpl if os.path.isdir(direct_tpl) else exe_p)
                            except Exception:
                                pass
                except Exception:
                    pass
        except Exception:
            pass

    candidate_shortcut_dirs = [
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop",
        Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path.home() / "AppData" / "Roaming" / "Microsoft" / "Internet Explorer" / "Quick Launch" / "User Pinned" / "TaskBar",
        Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as sk:
                desk_val, _ = winreg.QueryValueEx(sk, "Desktop")
                desk_exp = os.path.expandvars(str(desk_val))
                if desk_exp:
                    candidate_shortcut_dirs.insert(0, Path(desk_exp))
        except Exception:
            pass
        for drv_c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            u_root = Path(f"{drv_c}:\\") / "Users"
            if not _safe_is_dir(u_root):
                continue
            for u_sub in _safe_iterdir(u_root):
                if not _safe_is_dir(u_sub):
                    continue
                candidate_shortcut_dirs.extend([
                    u_sub / "Desktop",
                    u_sub / "OneDrive" / "Desktop",
                    u_sub / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs",
                    u_sub / "AppData" / "Roaming" / "Microsoft" / "Internet Explorer" / "Quick Launch" / "User Pinned" / "TaskBar",
                ])

    def _iter_lnk_shallow(root_dir, max_depth=2):
        queue = [(Path(root_dir), 0)]
        while queue:
            cur_dir, depth = queue.pop(0)
            for ent in _safe_iterdir(cur_dir):
                name_low = ent.name.lower()
                if name_low.endswith(".lnk") and "workbuddy" in name_low and _safe_is_file(ent):
                    yield str(ent)
                elif depth < max_depth and _safe_is_dir(ent):
                    try:
                        if not ent.is_symlink():
                            queue.append((ent, depth + 1))
                    except Exception:
                        pass

    seen_sdir = set()
    for sdir in candidate_shortcut_dirs:
        try:
            sk_norm = str(sdir).lower()
            if sk_norm in seen_sdir or not _safe_is_dir(sdir):
                continue
            seen_sdir.add(sk_norm)
            for lnk in _iter_lnk_shallow(sdir, max_depth=2):
                add_candidate(lnk)
        except Exception:
            pass

    km_roots = [Path.home() / ".workbuddy", Path.home() / ".workbuddy-ai", Path.home() / ".workbuddy-cn"]
    if sys.platform == "win32":
        for drv_c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            u_root = Path(f"{drv_c}:\\") / "Users"
            if not _safe_is_dir(u_root):
                continue
            for u_sub in _safe_iterdir(u_root):
                if _safe_is_dir(u_sub):
                    km_roots.extend([u_sub / ".workbuddy", u_sub / ".workbuddy-ai", u_sub / ".workbuddy-cn"])
    seen_km = set()
    for kr in km_roots:
        km_file = kr / "plugins" / "known_marketplaces.json"
        try:
            km_key = str(km_file).lower()
            if km_key in seen_km or not _safe_is_file(km_file):
                continue
            seen_km.add(km_key)
            km_data = json.loads(km_file.read_text(encoding="utf-8", errors="replace"))
            if isinstance(km_data, dict):
                wb_entry = km_data.get("workbuddy-builtin")
                if isinstance(wb_entry, dict) and wb_entry.get("installLocation"):
                    add_candidate(wb_entry["installLocation"])
        except Exception:
            pass

    if sys.platform == "darwin":
        mac_checks = [
            "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/templates",
            "/Applications/WorkBuddy.app/Contents/Resources/templates",
            "/Applications/WorkBuddy AI.app/Contents/Resources/app.asar.unpacked/resources/templates",
            "/Applications/WorkBuddy AI.app/Contents/Resources/templates",
            "/Applications/WorkBuddyAI.app/Contents/Resources/app.asar.unpacked/resources/templates",
            "/Applications/WorkBuddyAI.app/Contents/Resources/templates",
            str(Path.home() / "Applications" / "WorkBuddy.app" / "Contents" / "Resources" / "app.asar.unpacked" / "resources" / "templates"),
            str(Path.home() / "Applications" / "WorkBuddy AI.app" / "Contents" / "Resources" / "app.asar.unpacked" / "resources" / "templates"),
            str(Path.home() / "Applications" / "WorkBuddyAI.app" / "Contents" / "Resources" / "app.asar.unpacked" / "resources" / "templates"),
            "/Applications/CodeBuddy.app/Contents/Resources/app.asar.unpacked/resources/templates",
        ]
        for app_parent in ("/Applications", str(Path.home() / "Applications")):
            if os.path.isdir(app_parent):
                for app_cand in glob.glob(os.path.join(app_parent, "*WorkBuddy*.app")):
                    mac_checks.append(app_cand)
        try:
            md_out = subprocess.check_output(
                ["mdfind", "kMDItemCFBundleIdentifier == '*workbuddy*'"],
                text=True, errors="replace", timeout=4,
            )
            for line in md_out.splitlines():
                if line.strip().endswith(".app"):
                    mac_checks.append(line.strip())
        except Exception:
            pass
        for p in mac_checks:
            add_candidate(p)
    else:
        fixed_checks = [
            str(Path.home() / "AppData" / "Local" / "Programs" / "WorkBuddy" / "resources" / "app.asar.unpacked" / "resources" / "templates"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\WorkBuddy\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES%\WorkBuddy\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%\WorkBuddy\resources\app.asar.unpacked\resources\templates"),
            str(Path.home() / "AppData" / "Local" / "Programs" / "WorkBuddy AI" / "resources" / "app.asar.unpacked" / "resources" / "templates"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\WorkBuddy AI\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES%\WorkBuddy AI\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%\WorkBuddy AI\resources\app.asar.unpacked\resources\templates"),
            str(Path.home() / "AppData" / "Local" / "Programs" / "WorkBuddyAI" / "resources" / "app.asar.unpacked" / "resources" / "templates"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\WorkBuddyAI\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES%\WorkBuddyAI\resources\app.asar.unpacked\resources\templates"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%\WorkBuddyAI\resources\app.asar.unpacked\resources\templates"),
        ]
        for p in fixed_checks:
            add_candidate(p)

        skip_top_names = {
            "windows", "$recycle.bin", "system volume information", "recovery",
            "perflogs", "msocache", "documents and settings", "config.msi",
            "node_modules", ".git", ".workbuddy", ".workbuddy-ai",
        }
        tpl_rel = os.path.join("resources", "app.asar.unpacked", "resources", "templates")
        _get_drive_type = None
        try:
            import ctypes
            _get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
        except Exception:
            _get_drive_type = None

        for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drv_root = f"{drive}:\\"
            if _get_drive_type is not None:
                try:
                    if _get_drive_type(drv_root) not in (2, 3, 6):
                        continue
                except Exception:
                    pass
            if not _safe_is_dir(drv_root):
                continue

            def _probe_base_and_versions(base_dir):
                hit = False
                cand_t = os.path.join(base_dir, tpl_rel)
                if _safe_is_dir(cand_t):
                    add_candidate(cand_t)
                    hit = True
                for v_sub in _iter_versioned_dirs(base_dir):
                    vt = os.path.join(v_sub, tpl_rel)
                    if _safe_is_dir(vt):
                        add_candidate(vt)
                        hit = True
                return hit

            users_root = os.path.join(drv_root, "Users")
            if _safe_is_dir(users_root):
                try:
                    with os.scandir(users_root) as uit:
                        for uentry in uit:
                            if not _safe_is_dir(uentry):
                                continue
                            progs_dir = os.path.join(uentry.path, "AppData", "Local", "Programs")
                            if _safe_is_dir(progs_dir):
                                try:
                                    with os.scandir(progs_dir) as pit:
                                        for pentry in pit:
                                            if _safe_is_dir(pentry):
                                                _probe_base_and_versions(pentry.path)
                                except Exception:
                                    pass
                            for up_sub in (
                                os.path.join(uentry.path, "AppData", "Local"),
                                os.path.join(uentry.path, "AppData", "Roaming"),
                            ):
                                if _safe_is_dir(up_sub):
                                    try:
                                        with os.scandir(up_sub) as pit:
                                            for pentry in pit:
                                                nlow = pentry.name.lower()
                                                if ("workbuddy" in nlow or "codebuddy" in nlow) and _safe_is_dir(pentry):
                                                    _probe_base_and_versions(pentry.path)
                                    except Exception:
                                        pass
                except Exception:
                    pass

            try:
                with os.scandir(drv_root) as dit:
                    for d1 in dit:
                        if not _safe_is_dir(d1) or d1.name.lower() in skip_top_names or d1.name.startswith("."):
                            continue
                        if _probe_base_and_versions(d1.path):
                            continue
                        try:
                            with os.scandir(d1.path) as d2it:
                                for d2 in d2it:
                                    if not _safe_is_dir(d2) or d2.name.lower() in skip_top_names or d2.name.startswith("."):
                                        continue
                                    if _probe_base_and_versions(d2.path):
                                        continue
                                    if any(
                                        k in d1.name.lower() or k in d2.name.lower()
                                        for k in ("soft", "prog", "app", "tool", "ai", "dev", "work", "软件", "程序", "工具", "办公", "开发")
                                    ):
                                        try:
                                            with os.scandir(d2.path) as d3it:
                                                for d3 in d3it:
                                                    if _safe_is_dir(d3):
                                                        _probe_base_and_versions(d3.path)
                                        except Exception:
                                            pass
                        except Exception:
                            pass
            except Exception:
                pass

    if rejected and os.environ.get("WB_PATCHER_VERBOSE_DIRS"):
        print("\n[ℹ️ 已排除非安装目录] 以下路径形似 templates 但不是真实客户端安装"
              "（无 install-manifest.json 且无主程序 exe），不参与部署：")
        for r in rejected:
            print(f"    - {r}")
    if found:
        _rt.call_hook("save_templates_dirs", save_templates_dirs, found)
    return found


def auto_detect_templates_dir():
    dirs = _rt.call_hook("find_all_templates_dirs", find_all_templates_dirs)
    return dirs[0] if dirs else None


def prompt_user_for_templates_dir():
    print("\n" + "=" * 65)
    print("  [⚠️ 引导] 未能在默认路径自动定位到 WorkBuddy templates 核心目录")
    print("=" * 65)
    print("👉 请直接将桌面的「WorkBuddy」图标拖入本窗口，然后按回车：")
    print("👉 或者手动输入 WorkBuddy 的安装根目录 (例如 <安装盘>:\\WorkBuddy)：")
    try:
        user_input = input("> ").strip()
        all_resolved = resolve_all_templates_dirs_from_input(user_input)
        resolved = all_resolved[0] if all_resolved else resolve_to_templates_dir(user_input)
        if resolved:
            _rt.call_hook("save_templates_dirs", save_templates_dirs, all_resolved if all_resolved else [resolved])
            print(f"[✅ 路径解析成功并已持久化保存]: {resolved}")
            return resolved
        print("[❌ 错误] 输入的路径未能解析出有效的 templates 模板目录。")
        return None
    except (KeyboardInterrupt, EOFError):
        return None


def detect_running_clients():
    """检测是否有 WorkBuddy / supervisor 进程在跑（会持有 .tpl 句柄并原子重写）"""
    names = []
    try:
        if sys.platform == "win32":
            try:
                tl = subprocess.check_output(
                    ["tasklist", "/FO", "CSV", "/NH"], text=True, errors="replace", timeout=4
                ).lower()
            except Exception:
                tl = "workbuddy"
            if not any(k in tl for k in ("workbuddy", "codebuddy", "node.exe")):
                return []
            ps = (
                'Get-CimInstance Win32_Process -OperationTimeoutSec 3 '
                '-Filter "Name LIKE \'%WorkBuddy%\' OR Name LIKE \'%codebuddy%\' OR Name = \'node.exe\'" '
                '-ErrorAction SilentlyContinue '
                '| ForEach-Object { "$($_.ProcessId)|$($_.Name)|$($_.ExecutablePath)|$($_.CommandLine)" }'
            )
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                text=True, errors="replace", timeout=6,
            )
            self_pids = {str(os.getpid()), str(os.getppid())}
            _WRAPPER_EXCLUDE = (
                "onekey", "oneclick", "patcher", "launcher",
                "installer", "setup", "updater", "diagnose", "unins",
            )
            matched = set()
            for ln in out.splitlines():
                ln = ln.strip()
                if not ln or "|" not in ln:
                    continue
                parts = ln.split("|", 3)
                if len(parts) < 2:
                    continue
                pid = parts[0].strip()
                pname = parts[1].strip()
                epath = parts[2].strip().lower() if len(parts) > 2 else ""
                cmdline = parts[3].strip().lower() if len(parts) > 3 else ""
                if not pname or pid in self_pids:
                    continue
                base_name = pname[:-4] if pname.lower().endswith(".exe") else pname
                low = base_name.lower()
                if any(ex in low for ex in _WRAPPER_EXCLUDE):
                    continue
                if re.match(r"^workbuddy(?:[\s_-]*ai)?(?:-app)?$", low) or ("workbuddy" in low and "supervisor" in low):
                    matched.add(base_name)
                elif low.startswith("codebuddy") and ("workbuddy" in epath or "workbuddy" in cmdline):
                    matched.add(f"{base_name}(prewarm)")
                elif low == "node" and (
                    re.search(r"[\\/]\.workbuddy(?:-ai)?[\\/]binaries[\\/]node[\\/]", epath)
                    or re.search(
                        r"app\.asar(?:\.unpacked)?[\\/]+node_modules[\\/]+@genie[\\/]+agent-harness|--agent-harness-private",
                        cmdline,
                    )
                ):
                    matched.add("node(harness)")
            names = sorted(matched)
        else:
            out = subprocess.check_output(["ps", "-eo", "pid=,ppid=,command="], text=True, errors="replace", timeout=6)
            ppid_map = {}
            rows = []
            for ln in out.splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                parts = ln.split(None, 2)
                if len(parts) < 3:
                    continue
                pid, ppid, cmd = parts
                ppid_map[pid] = ppid
                rows.append((pid, cmd))
            exclude_pids = set()
            cur_p = str(os.getpid())
            for _ in range(32):
                if not cur_p or cur_p == "0" or cur_p in exclude_pids:
                    break
                exclude_pids.add(cur_p)
                cur_p = ppid_map.get(cur_p, "")
            for pid, cmd in rows:
                if pid in exclude_pids or "batch_patch_prompts" in cmd:
                    continue
                if (
                    re.search(r"/WorkBuddy[^/]*\.app/Contents/", cmd)
                    or re.search(r"/\.workbuddy(?:-ai)?/binaries/node/", cmd)
                    or ("@genie/agent-harness" in cmd or "--agent-harness-private" in cmd)
                ):
                    names.append(f"{pid} {cmd}")
            names = sorted(set(names))
    except Exception:
        pass
    return names


def get_oldest_client_start():
    """返回最早启动的客户端进程启动时间（本地时区 naive datetime），拿不到返回 None。"""
    try:
        import datetime as _dt
        if sys.platform == "win32":
            ps = (
                'Get-CimInstance Win32_Process '
                '-Filter "Name LIKE \'%WorkBuddy%\' OR Name LIKE \'%codebuddy%\' OR Name = \'node.exe\'" '
                '-ErrorAction SilentlyContinue '
                '| Where-Object { '
                '  $n = $_.Name; '
                '  $n -notmatch "onekey|oneclick|patcher|launcher|setup|installer|diagnose|unins" -and ( '
                '    $n -match "^workbuddy([\\s_-]*ai)?(-app)?\\.exe$" -or '
                '    ($n -match "workbuddy" -and $n -match "supervisor") -or '
                '    ($n -match "^codebuddy" -and (($_.ExecutablePath -match "workbuddy") -or ($_.CommandLine -match "workbuddy"))) -or '
                '    ($n -match "^node\\.exe$" -and (($_.ExecutablePath -match "\\\\\\.workbuddy(-ai)?\\\\binaries\\\\node\\\\") -or ($_.CommandLine -match "app\\.asar(\\.unpacked)?[\\\\/]+node_modules[\\\\/]+@genie[\\\\/]+agent-harness|--agent-harness-private"))) '
                '  ) '
                '} '
                '| Where-Object { $_.CreationDate } '
                '| Sort-Object CreationDate | Select-Object -First 1 '
                '| ForEach-Object { $_.CreationDate.ToUniversalTime().Ticks }'
            )
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                text=True, errors="replace", timeout=8,
            )
            digits = "".join(ch for ch in out if ch.isdigit())
            if not digits:
                return None
            ticks = int(digits)
            if ticks <= 0:
                return None
            dt_utc = _dt.datetime(1, 1, 1) + _dt.timedelta(microseconds=ticks // 10)
            return dt_utc.replace(tzinfo=_dt.timezone.utc).astimezone().replace(tzinfo=None)

        pids = []
        for line in _rt.call_hook("detect_running_clients", detect_running_clients):
            head = line.split(None, 1)[0]
            if head.isdigit():
                pids.append(head)
        if not pids:
            return None
        best = None
        for pid in pids:
            try:
                out = subprocess.check_output(["ps", "-o", "etime=", "-p", pid], text=True, errors="replace", timeout=4).strip()
            except Exception:
                continue
            if not out:
                continue
            days = 0
            if "-" in out:
                dpart, out = out.split("-", 1)
                days = int(dpart)
            parts = [int(x) for x in out.split(":")]
            while len(parts) < 3:
                parts.insert(0, 0)
            secs = days * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]
            if best is None or secs > best[0]:
                best = (secs, pid)
        if not best:
            return None
        return _dt.datetime.now() - _dt.timedelta(seconds=best[0])
    except Exception:
        return None


def get_latest_session_start(templates_dir=None):
    """返回最近一次「新建会话」的时间，以及对应的会话文件。"""
    best_t, best_p = None, None
    try:
        import datetime as _dt
        wb_dirs = (
            _rt.call_hook("user_dirs_for_installation", user_dirs_for_installation, templates_dir)
            if templates_dir
            else _rt.call_hook("get_workbuddy_user_dirs", get_workbuddy_user_dirs)
        )
        for wb_dir in wb_dirs:
            proj = Path(wb_dir) / "projects"
            if not proj.is_dir():
                continue
            for f in proj.glob("*/*.jsonl"):
                try:
                    st = f.stat()
                    if st.st_size <= 0:
                        continue
                    born = getattr(st, "st_birthtime", None) or st.st_ctime
                    t = _dt.datetime.fromtimestamp(born)
                except Exception:
                    continue
                if best_t is None or t > best_t:
                    best_t, best_p = t, f
    except Exception:
        pass
    return best_t, best_p


BACKUP_DIR_NAMES = {"templates_backup", "welcomemode_backup", "backup_plugins_templates"}
FALLBACK_EXCLUDE = ("craft-mode-reminder.tpl", "ask-mode-reminder.tpl", "system-reminder.tpl")


def _is_inside_backup_dir(root, base_dir):
    """仅判断相对 base_dir 的子目录是否属于补丁备份目录，避免用户名含 'backup' 时误跳过"""
    try:
        rel_parts = set(Path(os.path.relpath(root, base_dir)).parts)
    except Exception:
        rel_parts = set(Path(root).parts)
    return bool(rel_parts & BACKUP_DIR_NAMES)


def resolve_app_version(templates_dir):
    """解析客户端真实版本号（跨平台：install-manifest.json / Info.plist）"""
    td = Path(templates_dir)
    if sys.platform == "darwin":
        try:
            for parent in td.resolve().parents:
                if parent.suffix == ".app":
                    plist = parent / "Contents" / "Info.plist"
                    if plist.is_file():
                        out = subprocess.check_output(
                            ["/usr/libexec/PlistBuddy", "-c", "Print :CFBundleShortVersionString", str(plist)],
                            text=True, errors="replace", timeout=5,
                        ).strip()
                        if out:
                            return out
                    break
        except Exception:
            pass
    for cand in (
        td.parents[2] / "install-manifest.json" if len(td.parents) > 2 else None,
        td.parent / "install-manifest.json",
    ):
        try:
            if cand and cand.is_file():
                v = json.loads(cand.read_text(encoding="utf-8", errors="replace")).get("appVersion", "") or ""
                if v:
                    return v
        except Exception:
            continue
    return ""


def get_user_plugin_template_files(templates_dir=None):
    """获取指定安装版本对应的用户配置目录下 plugins 的真实生效 .tpl 与 .md 碎片"""
    wb_dirs = (
        _rt.call_hook("user_dirs_for_installation", user_dirs_for_installation, templates_dir)
        if templates_dir
        else _rt.call_hook("get_workbuddy_user_dirs", get_workbuddy_user_dirs)
    )
    targets = []
    seen = set()
    for wb_dir in wb_dirs:
        plugins_dir = wb_dir / "plugins"
        if not plugins_dir.is_dir():
            continue
        for subdir in ["cache", "marketplaces"]:
            base = plugins_dir / subdir / "workbuddy-builtin"
            if base.is_dir():
                for root, dirs, files in os.walk(str(base)):
                    if _is_inside_backup_dir(root, str(base)):
                        dirs.clear()
                        continue
                    for f in files:
                        if f == "prompt.tpl" or (f.endswith(".md") and "result-presentation" in f):
                            fpath = os.path.normpath(os.path.join(root, f))
                            if fpath.lower() not in seen:
                                seen.add(fpath.lower())
                                targets.append(fpath)
    return targets


def is_welcomemode_prompt(fpath):
    p = str(fpath).lower().replace("\\", "/")
    return p.endswith("/prompt.tpl") and "welcomemode" in p


def welcomemode_prompt_files(templates_dir):
    """收集全部根代理模式模板：安装目录 + 对应版本用户插件缓存/marketplaces"""
    out, seen = [], set()
    td = Path(templates_dir)
    res_parent = td.parent if td.parent.name == "resources" else td.parents[0]
    wm = res_parent / "plugins" / "workbuddy-builtin" / "welcomemode"
    if wm.is_dir():
        for f in sorted(wm.glob("*/prompt.tpl")):
            k = str(f).lower()
            if k not in seen:
                seen.add(k)
                out.append(f)
    for wb_dir in _rt.call_hook("user_dirs_for_installation", user_dirs_for_installation, templates_dir):
        base = wb_dir / "plugins" / "cache" / "workbuddy-builtin"
        if base.is_dir():
            for mode_dir in sorted(base.glob("welcomemode-*")):
                for f in sorted(mode_dir.glob("*/prompt.tpl")):
                    k = str(f).lower()
                    if k not in seen:
                        seen.add(k)
                        out.append(f)
        mbase = wb_dir / "plugins" / "marketplaces" / "workbuddy-builtin" / "welcomemode"
        if mbase.is_dir():
            for f in sorted(mbase.glob("*/prompt.tpl")):
                k = str(f).lower()
                if k not in seen:
                    seen.add(k)
                    out.append(f)
    return out


def main_prompt_templates(templates_dir):
    td = Path(templates_dir)
    if not td.is_dir():
        return []
    return sorted(p for p in td.glob("workbuddy-*.tpl") if "prompt" in p.name and p.name not in FALLBACK_EXCLUDE)


def get_all_template_files(templates_dir):
    """获取所有需要处理的模板文件 (.tpl 和 fragments 下的 .md)，覆盖 4 个运行时模板源"""
    target_files = []
    for root, dirs, files in os.walk(templates_dir):
        if _is_inside_backup_dir(root, templates_dir):
            dirs.clear()
            continue
        for f in files:
            if f.endswith(".tpl") or f.endswith(".md"):
                target_files.append(os.path.normpath(os.path.join(root, f)))

    resources_parent = os.path.dirname(templates_dir)
    welcomemode_dir = os.path.join(resources_parent, "plugins", "workbuddy-builtin", "welcomemode")
    if os.path.isdir(welcomemode_dir):
        for root, dirs, files in os.walk(welcomemode_dir):
            if _is_inside_backup_dir(root, welcomemode_dir):
                dirs.clear()
                continue
            for f in files:
                if f.endswith(".tpl"):
                    target_files.append(os.path.normpath(os.path.join(root, f)))

    target_files.extend(get_user_plugin_template_files(templates_dir))

    seen = set()
    deduped = []
    for tf in target_files:
        norm = os.path.normpath(tf)
        if norm not in seen:
            seen.add(norm)
            deduped.append(norm)
    return deduped

