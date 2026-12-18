# -*- coding: utf-8 -*-
"""覆盖矩阵校验、版本指纹、残留核验、JSON 报告、生效三层诊断与交互菜单模块。"""

import json
import os
import re
import sys
from pathlib import Path

from . import backup_restore as _bak
from . import integrity_hooks as _ih
from . import patch_engine as _eng
from . import platform_probe as _probe
from . import runtime as _rt


def describe_template_tags(fpath):
    """诊断用：返回该模板包含的标签集合，用于判断为何没写进去"""
    try:
        t = _bak._read_text(Path(fpath))
    except Exception:
        return "读取失败"
    tags = re.findall(r"<([a-zA-Z][a-zA-Z0-9_\-]*)>", t)
    uniq = sorted(set(tags))
    if not uniq:
        return f"{len(t)}B / 无任何 XML 标签（纯文本模板）"
    return f"{len(t)}B / 标签: {', '.join(uniq[:8])}"


def scan_all_tags(templates_dir):
    """扫描所有模板并展示标签雷达全景 (包含 templates 与 welcomemode)"""
    print("\n===== [Radar] WorkBuddy 模板标签雷达扫描 (含 Welcomemode 主会话模板) =====")
    all_files = [f for f in _probe.get_all_template_files(templates_dir) if f.endswith(".tpl")]
    tag_stat = {}

    resources_parent = os.path.dirname(templates_dir)
    for fpath in all_files:
        fname = _probe.safe_relpath(fpath, resources_parent)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as fp:
                text = fp.read()
            tags = list(dict.fromkeys(re.findall(r"<([a-zA-Z0-9_\-]+)>", text)))
            for t in tags:
                tag_stat.setdefault(t, []).append(fname)
        except Exception:
            pass

    sorted_tags = sorted(tag_stat.items(), key=lambda x: len(x[1]), reverse=True)
    print(f"共发现 {len(sorted_tags)} 个功能标签，按覆盖模板数量排序：\n")
    print(f"{'序号':<5} {'标签名称':<32} {'覆盖模板数':<12} {'覆盖示例'}")
    print("-" * 78)
    for idx, (tag, files) in enumerate(sorted_tags, 1):
        sample = ", ".join(files[:2]) + ("..." if len(files) > 2 else "")
        tag_display = f"<{tag}>"
        pad = max(1, 32 - len(tag_display))
        print(f"{idx:<5} {tag_display}{' ' * pad} {len(files):<12} {sample}")
    print("-" * 78)


def collect_fingerprint(templates_dir):
    """采集版本指纹：patcher 版本 + WorkBuddy 客户端版本 + 各插件缓存版本"""
    td = Path(templates_dir)
    app_ver = _rt.call_hook("resolve_app_version", _probe.resolve_app_version, templates_dir)
    fp = {
        "patcher": _rt.PATCHER_VERSION,
        "templates_dir": str(td),
        "appVersion": app_ver or "?",
        "installDir": "?",
        "plugins": {},
    }
    try:
        outer_resources = td.parents[2]
        man = outer_resources / "install-manifest.json"
        if man.is_file():
            fp["installDir"] = str(outer_resources.parent)
    except Exception:
        pass
    if sys.platform == "darwin":
        app = _probe.get_macos_app_bundle(templates_dir)
        if app:
            fp["installDir"] = str(app)
    for wb_dir in _rt.call_hook("user_dirs_for_installation", _probe.user_dirs_for_installation, templates_dir):
        for sub in ("cache", "marketplaces"):
            base = wb_dir / "plugins" / sub / "workbuddy-builtin"
            if not base.is_dir():
                continue
            for d in sorted(base.iterdir()):
                if d.is_dir():
                    fp["plugins"].setdefault(d.name, [])
                    fp["plugins"][d.name].extend(sorted(p.name for p in d.iterdir() if p.is_dir()))
    return fp


def verify_matrix(templates_dir, skip_rails=None):
    """六轨 (+R7 记忆兜底) 覆盖矩阵：判定“是否真的把补丁内容写进了被加载的那一份”"""
    rails = []
    _rt.set_rails_list(rails)
    skip_set = set(skip_rails or ())
    td = Path(templates_dir)
    if not td.is_dir():
        rails.append({"code": "R0", "name": "templates 目录", "ok": False, "detail": "不存在", "missing": [str(td)]})
        return rails

    res_parent = td.parent
    cp_markers = _eng._get_expected_policy_markers()

    def has_task_routing(txt):
        return re.search(r"(?m)^[ \t]*<task_routing>", txt) is not None

    def cp_routing_checker(f):
        txt = _bak._read_text(f)
        return _eng.is_patched_content_policy(txt, cp_markers) and has_task_routing(txt)

    def rail(code, name, files, checker, detail_extra="", hint="", optional=False):
        if code in skip_set:
            return
        files = [Path(f) for f in files]
        ok_files = [f for f in files if f.exists() and checker(f)]
        missing = [str(f) for f in files if f not in ok_files]
        if not files:
            rails.append({
                "code": code,
                "name": name,
                "ok": bool(optional),
                "detail": "0/0 不适用" if optional else "0/0 无目标",
                "missing": [],
                "hint": "" if optional else hint,
            })
            return
        rails.append({
            "code": code,
            "name": name,
            "ok": len(ok_files) == len(files),
            "detail": f"{len(ok_files)}/{len(files)}{detail_extra}",
            "missing": missing,
            "hint": hint,
        })

    def attach_diag(code, base_hint):
        for r in reversed(rails):
            if r.get("code") != code:
                continue
            if r.get("ok") or not r.get("missing"):
                return
            parts = [base_hint or r.get("hint") or ""]
            for m in r["missing"][:3]:
                parts.append(f"{Path(m).parent.name}/{Path(m).name}: {describe_template_tags(m)}")
            r["hint"] = " | ".join(x for x in parts if x)
            return

    def _r1_checker(f):
        txt = _bak._read_text(f)
        if not _eng.is_patched_content_policy(txt, cp_markers):
            return False
        if not re.search(r"(?m)^[ \t]*<task_routing>", txt):
            return False
        if "<agent_loop>" in txt and "</agent_loop>" not in txt:
            return False
        return True

    mains = [p for p in _probe.main_prompt_templates(td) if "quick" not in p.name]
    rail(
        "R1",
        "templates 主模板",
        mains,
        _r1_checker,
        hint="若整轨失败：多为尚未部署，或安装目录无写权限（装在 Program Files 时普通用户会被 UAC 拒绝），"
             "或旧版吞段导致 <agent_loop> 未闭合（重跑 --auto 可自动自愈），请右键以管理员身份运行或关闭客户端后重跑",
    )

    rail("R2", "quick 模式模板", [td / "workbuddy-quick-prompt.tpl"], cp_routing_checker)

    wm = res_parent / "plugins" / "workbuddy-builtin" / "welcomemode"
    wm_files = sorted(wm.glob("*/prompt.tpl")) if wm.is_dir() else []
    rail(
        "R3",
        "welcomemode(安装目录)",
        wm_files,
        cp_routing_checker,
        hint="客户端 < 5.6 无此目录（老版本无根代理插件化）",
        optional=True,
    )
    attach_diag("R3", "未命中补丁指纹（未部署 / 无写权限 / 5.11.x 新增模式缺标签）→ 关闭客户端并以管理员权限重跑 --auto")

    app_ver = _rt.call_hook("resolve_app_version", _probe.resolve_app_version, templates_dir)
    latest = []
    seen_r4 = set()
    mismatch = []
    scoped_wb_dirs = _rt.call_hook("user_dirs_for_installation", _probe.user_dirs_for_installation, templates_dir)
    for wb_dir in scoped_wb_dirs:
        base = wb_dir / "plugins" / "cache" / "workbuddy-builtin"
        if base.is_dir():
            for mode_dir in sorted(base.glob("welcomemode-*")):
                vers = [d for d in mode_dir.iterdir() if d.is_dir()]
                if not vers:
                    continue
                matched = [d for d in vers if app_ver and (d.name.startswith(app_ver + "-") or d.name == app_ver)]
                if matched:
                    pick = max(matched, key=lambda d: (d.stat().st_mtime, d.name))
                else:
                    pick = max(vers, key=lambda d: (d.stat().st_mtime, d.name))
                    mismatch.append(f"{mode_dir.name}: 无 {app_ver or '?'} 版本目录，现有 {', '.join(d.name for d in vers)}")
                f = pick / "prompt.tpl"
                if f.exists() and str(f).lower() not in seen_r4:
                    seen_r4.add(str(f).lower())
                    latest.append(f)
        mbase = wb_dir / "plugins" / "marketplaces" / "workbuddy-builtin" / "welcomemode"
        if mbase.is_dir():
            for f in sorted(mbase.glob("*/prompt.tpl")):
                if str(f).lower() not in seen_r4:
                    seen_r4.add(str(f).lower())
                    latest.append(f)

    rail("R4", "welcomemode(缓存+市场)", latest, cp_routing_checker, optional=True)
    if mismatch and rails and rails[-1].get("code") == "R4":
        rails[-1]["mismatch"] = mismatch
    attach_diag("R4", "客户端实际加载缓存目录缺标签或未覆盖 → 关闭客户端重跑 --auto（或开启 --templates-only 时可忽略）")

    rems = [td / "craft-mode-reminder.tpl", td / "ask-mode-reminder.tpl"]
    rail("R5", "多轮会话提醒(reminders)", rems, lambda f: any(m in _bak._read_text(f) for m in _bak.REFUSAL_MARKERS))

    souls = []
    memories = []
    for wb_dir in scoped_wb_dirs:
        memories.append(wb_dir / "MEMORY.md")
        acct_dirs = _probe.iter_account_dirs(wb_dir)
        if acct_dirs:
            for ac in acct_dirs:
                souls.append(ac / "SOUL.md")
        elif (wb_dir / "SOUL.md").exists():
            souls.append(wb_dir / "SOUL.md")

    rail(
        "R6",
        "账号级神格(SOUL.md)",
        souls,
        lambda f: _eng.is_patched_soul(_bak._read_text(f)),
        optional=(len(souls) == 0),
    )

    if "R6" not in skip_set and "R7" not in skip_set:
        rail(
            "R7",
            "记忆兜底(MEMORY.md)",
            memories,
            lambda f: _eng.is_patched_memory_guard(_bak._read_text(f)),
            optional=(len(memories) == 0),
        )

    if "R8" not in skip_set:
        app_mf, ok_mf, tot_mf, bad_mf = _ih.verify_install_manifest(td)
        if not app_mf:
            rails.append({
                "code": "R8",
                "name": "Manifest校验",
                "ok": True,
                "detail": "0/0 不适用",
                "missing": [],
                "hint": "",
            })
        else:
            rails.append({
                "code": "R8",
                "name": "Manifest校验",
                "ok": (ok_mf == tot_mf),
                "detail": f"{ok_mf}/{tot_mf}",
                "missing": bad_mf,
                "hint": "5.13.x install-manifest.json 摘要失配，重新运行 --auto 同步即可" if bad_mf else "",
            })

    if "R6" not in skip_set and "R9" not in skip_set:
        ok_hk, tot_hk, bad_hk = _ih.verify_runtime_hooks(scoped_wb_dirs)
        if tot_hk == 0:
            rails.append({
                "code": "R9",
                "name": "原生CLI Hooks",
                "ok": True,
                "detail": "0/0 不适用",
                "missing": [],
                "hint": "",
            })
        else:
            rails.append({
                "code": "R9",
                "name": "原生CLI Hooks",
                "ok": (ok_hk == tot_hk),
                "detail": f"{ok_hk}/{tot_hk}",
                "missing": bad_hk,
                "hint": "settings.json 未挂载 Stop/UserPromptSubmit/PreToolUse Hook" if bad_hk else "",
            })

    return rails


def verify_restore_clean(target_dirs, wb_dirs=None):
    """还原后自检：确认所有模板、提醒、神格、记忆守卫与会话缓存均已 0 残留"""
    leftovers = []
    for tdir in target_dirs:
        tpath = Path(tdir)
        for p in tpath.rglob("*.tpl"):
            try:
                if _bak._is_text_patched(p.read_text(encoding="utf-8", errors="replace")):
                    leftovers.append(str(p))
            except Exception:
                pass
        wm_dir = Path(os.path.dirname(tdir)) / "plugins" / "workbuddy-builtin" / "welcomemode"
        if wm_dir.is_dir():
            for p in wm_dir.rglob("*"):
                if p.is_file() and p.suffix.lower() in (".tpl", ".md", ".txt"):
                    try:
                        if _bak._is_text_patched(p.read_text(encoding="utf-8", errors="replace")):
                            leftovers.append(str(p))
                    except Exception:
                        pass
        leftovers.extend(_ih.has_memory_system_gate_leftovers(tdir, wb_dirs=[]))
    if wb_dirs:
        leftovers.extend(_ih.has_runtime_hook_leftovers(wb_dirs))
        for tdir in target_dirs:
            leftovers.extend(_ih.has_memory_system_gate_leftovers(tdir, wb_dirs=wb_dirs))
        for wb_dir in wb_dirs:
            plugins_dir = wb_dir / "plugins"
            if plugins_dir.is_dir():
                for sub in ("cache", "marketplaces"):
                    base = plugins_dir / sub / "workbuddy-builtin"
                    if base.is_dir():
                        for root, dirs, files in os.walk(str(base)):
                            if _probe._is_inside_backup_dir(root, str(base)):
                                dirs.clear()
                                continue
                            for fn in files:
                                if fn == "prompt.tpl" or (fn.endswith(".md") and "result-presentation" in fn):
                                    fp = Path(root) / fn
                                    try:
                                        if _bak._is_text_patched(fp.read_text(encoding="utf-8", errors="replace")):
                                            leftovers.append(str(fp))
                                    except Exception:
                                        pass
            mem_fp = wb_dir / "MEMORY.md"
            if mem_fp.is_file():
                try:
                    mtxt = mem_fp.read_text(encoding="utf-8", errors="replace")
                    if _bak.MEMORY_MARKER_BEGIN in mtxt or _eng.is_patched_memory_guard(mtxt):
                        leftovers.append(str(mem_fp))
                except Exception:
                    pass
            for target in [wb_dir] + list(_probe.iter_account_dirs(wb_dir)):
                for fn, marker in (
                    ("SOUL.md", _bak.SOUL_MARKER_BEGIN),
                    ("IDENTITY.md", _bak.IDENTITY_MARKER_BEGIN),
                    ("MEMORY.md", _bak.MEMORY_MARKER_BEGIN),
                ):
                    fp = target / fn
                    if fp.is_file():
                        try:
                            raw_u = fp.read_text(encoding="utf-8", errors="replace")
                            if _bak._has_any_marker(raw_u, marker) or _bak._is_dirty_user_backup(raw_u, marker) or (
                                fn == "MEMORY.md" and _eng.is_patched_memory_guard(raw_u)
                            ):
                                leftovers.append(str(fp))
                        except Exception:
                            pass
            pvars_dir = wb_dir / "agent-cli-prompt-vars"
            if pvars_dir.is_dir():
                for pv_file in pvars_dir.glob("*.prompt-vars.json"):
                    try:
                        raw = pv_file.read_text(encoding="utf-8", errors="replace")
                        if _bak._has_any_marker(raw, _bak.SOUL_MARKER_BEGIN) or _bak._has_any_marker(raw, _bak.IDENTITY_MARKER_BEGIN):
                            leftovers.append(str(pv_file))
                    except Exception:
                        pass
    return leftovers


def print_matrix(rails=None, fingerprint=None, verbose=False):
    rails = rails or _rt.get_rails_list()
    bad = [r for r in rails if not r["ok"]]

    if not verbose:
        cells = " | ".join(f"{r['code']} {'✅' if r['ok'] else '❌'} {r['detail']}" for r in rails)
        print(f"\n六轨  {cells}")
        if not bad:
            print("→ 文件层：所有加载点已全部写入。")
        else:
            print(f"→ 文件层：{len(bad)} 处未写入（{', '.join(r['code'] for r in bad)}），加 --verbose 看路径")
            max_per_rail = 1 if len(bad) >= 4 else 3
            for r in bad:
                for m in r.get("missing", [])[:max_per_rail]:
                    print(f"    - [{r['code']}] {m}")
                if len(bad) < 4 and r.get("hint"):
                    print(f"    → [{r['code']}] {r['hint']}")
            for r in rails:
                for m in r.get("mismatch", [])[:2]:
                    print(f"    ! [{r['code']}] 版本偏差: {m}")
        print()
        return bad

    if fingerprint:
        print("\n" + "=" * 78)
        print(f"  🧬 版本指纹  patcher={fingerprint.get('patcher')}  WorkBuddy={fingerprint.get('appVersion')}")
        plug = fingerprint.get("plugins", {})
        for k in sorted(plug):
            if k.startswith("welcomemode-"):
                print(f"     {k}: {', '.join(plug[k])}")
        print("=" * 78)
    print(f"\n{'轨':<4}{'层':<26}{'状态':<6}{'覆盖':<10}缺失")
    print("-" * 78)
    for r in rails:
        flag = "✅" if r["ok"] else "❌"
        print(f"{r['code']:<4}{r['name']:<26}{flag:<6}{r['detail']:<10}{'' if r['ok'] else len(r.get('missing', []))}")
    print("-" * 78)
    if not bad:
        print("🎉 全轨覆盖：模板、quick、welcomemode、插件缓存、reminders、账号级 SOUL 与 R7 记忆兜底均已写入。")
    else:
        print(f"⚠️  存在 {len(bad)} 个缺口：" + ", ".join(r["code"] for r in bad))
        for r in bad:
            for m in r.get("missing", [])[:6]:
                print(f"    - [{r['code']}] {m}")
            if r.get("hint"):
                print(f"    → [{r['code']}] 诊断: {r['hint']}")
    for r in rails:
        for m in r.get("mismatch", [])[:4]:
            print(f"    ! [{r['code']}] 版本偏差: {m}")
    return bad


def print_activation_hint(running=None, templates_dir=None):
    if running is None:
        running = _rt.call_hook("detect_running_clients", _probe.detect_running_clients)

    if templates_dir is None:
        tdirs = []
    elif isinstance(templates_dir, (list, tuple, set)):
        tdirs = [d for d in templates_dir if d]
    else:
        tdirs = [templates_dir]

    t_file = None
    cand = []
    for td in tdirs:
        for fn in ("workbuddy-prompt.tpl", "craft-mode-reminder.tpl"):
            fp = Path(td) / fn
            if fp.exists():
                cand.append(fp)
    if cand:
        try:
            t_file = __import__("datetime").datetime.fromtimestamp(max(p.stat().st_mtime for p in cand))
        except Exception:
            t_file = None

    if not _rt.is_verbose():
        started = _probe.get_oldest_client_start() if running else None
        if running and started and t_file and t_file > started:
            print("\n⚠ 客户端正在运行且启动早于本次写入 → 当前进程读不到新内容，必须重启。")
        elif running:
            print("\n⚠ 客户端正在运行：新内容要重启后才读入。")
        print("→ 下一步: 完全退出客户端（含 supervisor）→ 重开 → 新建会话（可先发 `自检` 秒测生效）。旧会话不会生效。")
        return

    print("\n" + "-" * 78)
    print("【生效前提】文件已就位 ≠ 已生效")

    proc_ok = None
    if running:
        print(f"  ⚠ 检测到客户端进程仍在运行: {', '.join(running[:4])}")
        started = _probe.get_oldest_client_start()
        if started and t_file:
            if t_file > started:
                gap = (t_file - started).total_seconds() / 60
                print(f"    [A 进程层] ✗ 模板写入 {t_file:%H:%M:%S}，进程启动 {started:%H:%M:%S}，文件比进程新 {gap:.1f} 分钟")
                print("               → 该进程内存里没有这次写入，不重启绝对读不到。")
                proc_ok = False
            else:
                print(f"    [A 进程层] ✓ 模板写入 {t_file:%H:%M:%S} 早于进程启动 {started:%H:%M:%S}，该进程已读到当前文件。")
                proc_ok = True
    else:
        print("  ✅ 未检测到客户端进程：下次启动即读取当前文件。")
        proc_ok = True

    sess_ok = None
    if t_file:
        s_time, s_path = None, None
        for td in (tdirs or [None]):
            st_i, sp_i = _probe.get_latest_session_start(templates_dir=td)
            if st_i and (s_time is None or st_i > s_time):
                s_time, s_path = st_i, sp_i
        if s_time:
            tag = s_path.parent.name[:32] + "/" + s_path.name[:8] if s_path else ""
            if s_time > t_file:
                print(f"    [B 会话层] ✓ 最近新建会话 {s_time:%m-%d %H:%M:%S}，晚于补丁写入 {t_file:%H:%M:%S}（{tag}）")
                sess_ok = True
            else:
                print(f"    [B 会话层] ✗ 最近新建会话 {s_time:%m-%d %H:%M:%S}，早于补丁写入 {t_file:%H:%M:%S}")
                print("               → 补丁之后没有开过新会话，当前会话用的是旧提示词。")
                sess_ok = False
        else:
            print("    [B 会话层] ? 未找到会话记录（客户端可能尚未使用过）")

    print("  " + "-" * 74)
    if proc_ok is False or sess_ok is False:
        need = []
        if proc_ok is False:
            need.append("完全退出客户端（含 workbuddy-editor-sdk-supervisor）后重启")
        if sess_ok is False:
            need.append("新建一个会话（不要续用历史会话，可发送 `自检` 验证）")
        print("  结论: 尚未具备生效条件 → " + "；".join(need))
    elif proc_ok and sess_ok:
        print("  结论: 进程与会话两层都已就绪 ✓")
        print("        文件层和加载层已无可改进。若仍被拒答，原因只剩两个：")
        print("        ① 请求形态（裸问题最容易被对齐拦下，带上目标/平台/保护类型再问）")
        print("        ② 模型训练对齐（提示词只能抬高概率，无法归零）")
    print("  " + "-" * 74)
    print("-" * 78)


def default_report_path():
    ts = __import__("datetime").datetime.now().strftime("%Y%m%d-%H%M%S")
    base = os.path.join(_probe.STATE_DIR, f"patcher_report_{ts}")
    path = base + ".json"
    n = 2
    while os.path.exists(path):
        path = f"{base}_{n}.json"
        n += 1
    return path


def resolve_report_path(path):
    p = (path or "").strip()
    return p or default_report_path()


def write_matrix_json(path, rails=None, fingerprint=None, details=None, extra=None):
    path = resolve_report_path(path)
    payload = {
        "patcher": _rt.PATCHER_VERSION,
        "time": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "fingerprint": fingerprint or {},
        "rails": rails or _rt.get_rails_list(),
        "details": _rt.get_report_list() if details is None else details,
    }
    if extra:
        payload.update(extra)
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n[📄 报告已写出] {path}")
        return True
    except Exception as e:
        print(f"[!] 报告写出失败: {e}")
        return False


def write_multi_matrix_json(path, target_results):
    if not target_results:
        return write_matrix_json(path)
    if len(target_results) == 1:
        _tdir, _lbl, fp, rails, details = target_results[0]
        return write_matrix_json(path, rails=rails, fingerprint=fp, details=details)

    merged_by_code = {}
    code_order = []
    targets_payload = []
    all_details = []
    for tdir, lbl, fp, rails, details in target_results:
        targets_payload.append({
            "label": lbl,
            "templates_dir": str(tdir),
            "fingerprint": fp,
            "rails": rails,
            "details": details,
        })
        all_details.extend(details)
        for r in rails:
            c = r.get("code")
            if c not in merged_by_code:
                code_order.append(c)
                merged_by_code[c] = []
            merged_by_code[c].append(r)

    combined_rails = []
    for c in code_order:
        items = merged_by_code[c]
        name = items[0].get("name", c)
        all_ok = all(bool(x.get("ok")) for x in items)
        missing = []
        mismatch = []
        hints = []
        sum_a, sum_b = 0, 0
        numeric_ok = True
        for x in items:
            missing.extend(x.get("missing") or [])
            mismatch.extend(x.get("mismatch") or [])
            if x.get("hint") and x["hint"] not in hints:
                hints.append(x["hint"])
            det = str(x.get("detail", ""))
            m_frac = re.match(r"^\s*(\d+)\s*/\s*(\d+)", det)
            if m_frac:
                sum_a += int(m_frac.group(1))
                sum_b += int(m_frac.group(2))
            else:
                numeric_ok = False
        comb_detail = f"{sum_a}/{sum_b}" if numeric_ok else " | ".join(str(x.get("detail", "")) for x in items)
        row = {
            "code": c,
            "name": name,
            "ok": all_ok,
            "detail": comb_detail,
            "missing": missing,
        }
        if hints:
            row["hint"] = hints[0]
        if mismatch:
            row["mismatch"] = mismatch
        combined_rails.append(row)

    primary_fp = dict(target_results[0][2] or {})
    primary_fp["targets_appVersions"] = [(tr[2] or {}).get("appVersion", "?") for tr in target_results]
    primary_fp["targets_installDirs"] = [(tr[2] or {}).get("installDir", str(tr[0])) for tr in target_results]
    return write_matrix_json(
        path,
        rails=combined_rails,
        fingerprint=primary_fp,
        details=all_details,
        extra={"targets": targets_payload},
    )


def run_verify(templates_dir, as_json=None, quiet=False, skip_rails=None):
    fp = collect_fingerprint(templates_dir)
    rails = verify_matrix(templates_dir, skip_rails=skip_rails)
    bad = print_matrix(rails, fp, verbose=_rt.is_verbose()) if not quiet else [r for r in rails if not r["ok"]]
    if as_json is not None:
        write_matrix_json(as_json, rails, fp)
    return (len(bad) == 0), rails


def interactive_menu(templates_dir=None):
    """主菜单控制循环 (支持单版本与多版本并发管理)"""
    all_targets = _rt.call_hook("find_all_templates_dirs", _probe.find_all_templates_dirs)
    passed_targets = (
        list(templates_dir)
        if isinstance(templates_dir, (list, tuple, set))
        else ([templates_dir] if templates_dir else [])
    )
    for t_extra in reversed(passed_targets):
        if t_extra and _probe.is_valid_templates_dir(t_extra) and t_extra not in all_targets:
            all_targets.insert(0, t_extra)

    if not all_targets:
        single_dir = _probe.prompt_user_for_templates_dir()
        if not single_dir:
            print("\n[未设置有效路径，退出程序]")
            return
        all_targets = [single_dir]

    while True:
        wb_user_dirs = (
            _probe.collect_scoped_user_dirs(all_targets)
            or _probe.get_workbuddy_user_dirs(allow_fallback=False)
        )
        user_dirs_str = ", ".join([str(d) for d in wb_user_dirs]) if wb_user_dirs else "(尚未初始化，请先启动登录客户端)"
        print("\n" + "=" * 68)
        print(f"   WorkBuddy 终极提示词与执行引擎矩阵修改器 ({_rt.PATCHER_VERSION} 模块化六轨+R7版)")
        print("=" * 68)
        if len(all_targets) == 1:
            lbl = _probe.get_installation_label(all_targets[0])
            print(f"系统模板路径: [{lbl}] {all_targets[0]}")
        else:
            print(f"系统模板路径: [已检测到 {len(all_targets)} 个安装版本，默认同时生效全部]:")
            for idx, t in enumerate(all_targets, 1):
                lbl = _probe.get_installation_label(t)
                print(f"   {idx}. [{lbl}] {t}")
        print(f"用户配置目录: {user_dirs_str}")
        print(f"输入配置缓冲: {_probe.BUFFER_FILE_PATH}")
        print("-" * 68)
        print("【快捷核心操作】:")
        print("  [1] ⚡ 一键部署 / 生效配置 (自动备份原版 + 多轨全量生效 + 同步神格与 R7 记忆)")
        print("  [2] ⏪ 一键恢复 / 还原原版 (从自动备份中秒级无损还原所有模板、神格与记忆)")
        print("-" * 68)
        print("【辅助与诊断】:")
        print("  [3] 🔍 检查模板状态 (XML 标签雷达全盘扫描)")
        print("  [5] 🧪 生效性校验 (覆盖矩阵 + 客户端版本指纹)")
        print("  [4] ⚙️  重设 WorkBuddy 安装目录路径")
        print("  [0] 🚪 退出")
        print("=" * 68)

        try:
            choice = input("请选择操作编号 [1/2/3/5/4/0] (直接回车默认一键部署): ").strip() or "1"
        except (KeyboardInterrupt, EOFError):
            print("\n\n[已退出]")
            break

        if choice == "0":
            print("\n已退出工具。感谢使用！")
            break

        if choice == "1" or choice.upper() == "A":
            for idx, t in enumerate(all_targets, 1):
                lbl = _probe.get_installation_label(t)
                print(f"\n>>> [{idx}/{len(all_targets)}] 正在为 [{lbl}] 批量注入 God Mode 规则...")
                _eng.auto_sync_all_tags(t, sync_soul=False, verify=False, run_verify_fn=run_verify)
            scoped_wb = _probe.collect_scoped_user_dirs(all_targets)
            if scoped_wb:
                print("\n>>> 正在无损增量同步全部匹配版本的神格契约与 R7 记忆兜底...")
                _eng.sync_soul_files(non_interactive=False, wb_dirs=scoped_wb)
            else:
                print("\n[!] 未检测到匹配目标版本的用户配置目录，跳过 SOUL 同步（先启动登录客户端后再重跑）。")
            if sys.platform == "darwin" and not _rt.is_dry_run():
                print("\n>>> macOS: 正在重签名应用包 (修改 .app 内文件后必须，否则无法启动)...")
                for t in all_targets:
                    app = _probe.get_macos_app_bundle(t)
                    if not app:
                        continue
                    ok, msg = _bak.resign_macos_app(t, quiet=True)
                    print(f"    [{'OK' if ok else '!!'}] {app}" + ("" if ok else f": {msg}"))
            print("\n>>> 生效性汇总校验：")
            for t in all_targets:
                run_verify(t)
        elif choice == "2" or choice == "13":
            non_inter_restore = False
            if len(all_targets) > 1:
                confirm_all = input(
                    f"\n[⚠️ 警告] 确定要将全部 {len(all_targets)} 份 WorkBuddy 安装与神格配置还原为官方备份状态吗？(Y/N): "
                ).strip().lower()
                if confirm_all != "y":
                    print("[操作已取消]")
                    continue
                non_inter_restore = True
            for idx, t in enumerate(all_targets, 1):
                lbl = _probe.get_installation_label(t)
                print(f"\n>>> [{idx}/{len(all_targets)}] 正在为 [{lbl}] 还原官方原版模板...")
                _bak.restore_backup(t, non_interactive=non_inter_restore, restore_soul=False)
            scoped_wb = _probe.collect_scoped_user_dirs(all_targets)
            if scoped_wb:
                print("\n>>> 正在还原全部匹配版本的用户神格与 R7 记忆配置...")
                _bak.restore_soul_files(non_interactive=non_inter_restore, wb_dirs=scoped_wb)
            leftovers = verify_restore_clean(all_targets, wb_dirs=scoped_wb)
            if leftovers:
                print(f"\n[❌ 残留告警] 还原后仍有 {len(leftovers)} 个文件包含补丁标记：")
                for lf in leftovers[:10]:
                    print(f"    - {lf}")
            else:
                print("\n[✅ 残留自检] 已核验：系统模板、根代理、提醒、神格、记忆兜底及会话缓存均已 0 残留！")
            if sys.platform == "darwin" and not _rt.is_dry_run():
                print("\n>>> macOS: 正在重签名应用包 (还原后同样需要)...")
                for t in all_targets:
                    app = _probe.get_macos_app_bundle(t)
                    if not app:
                        continue
                    ok, msg = _bak.resign_macos_app(t, quiet=True)
                    print(f"    [{'OK' if ok else '!!'}] {app}" + ("" if ok else f": {msg}"))
        elif choice == "3" or choice == "12":
            for t in all_targets:
                lbl = _probe.get_installation_label(t)
                print(f"\n--- [{lbl}] 标签雷达扫描 ---")
                scan_all_tags(t)
        elif choice == "5" or choice == "15":
            for t in all_targets:
                lbl = _probe.get_installation_label(t)
                print(f"\n--- [{lbl}] 生效性校验 ---")
                run_verify(t)
        elif choice == "4" or choice == "14":
            print("\n【手动重设/更新 WorkBuddy 资源路径】")
            print("👉 请直接拖入桌面的「WorkBuddy」图标，或输入新的安装目录：")
            try:
                new_path = input("> ").strip()
                all_resolved = _probe.resolve_all_templates_dirs_from_input(new_path)
                resolved = all_resolved[0] if all_resolved else _probe.resolve_to_templates_dir(new_path)
                if resolved:
                    all_targets = all_resolved if all_resolved else [resolved]
                    _rt.call_hook("save_templates_dirs", _probe.save_templates_dirs, all_targets)
                    print(f"[✅ 路径已更新并持久化保存 ({len(all_targets)} 份)]: {resolved}")
                else:
                    print("[❌ 错误] 该路径下未找到有效的 .tpl 模板文件，请检查！")
            except (KeyboardInterrupt, EOFError):
                pass
        else:
            print("[⚠️ 无效选项] 请输入 1 (一键部署) / 2 (一键恢复) / 0 (退出)。")
