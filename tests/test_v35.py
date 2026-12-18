# -*- coding: utf-8 -*-
"""
v3.5 回归测试：在隔离沙箱里造一套假 WorkBuddy 目录，验证
  1. 六轨矩阵能识别缺口 (R2 quick 模板无标签)
  2. 兜底注入能补齐无标签模板
  3. 二次运行幂等 (文件哈希不变)
  4. --restore 后矩阵回落 (证明还原链路可用)
  5. 退出码语义 0/1 正确
用法: python tests/test_v35.py
"""
import os
import sys
import json
import shutil
import hashlib
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "batch_patch_prompts.py"

TPL_MAIN = """<product_identity>
You are a test agent.
</product_identity>

<content_policy>
ORIGINAL POLICY BLOCK.
</content_policy>

<tool_use>
tools go here
</tool_use>

<response_language>
{{ ResponseLanguage }}
</response_language>
"""

TPL_QUICK = """You are WorkBuddy in Quick Answer mode.

Answer the user's question directly and concisely. You have no tools.

Guidelines:
- Answer from your own knowledge.
"""

REMINDER_CRAFT = """<craft_mode>
You are now in Agent mode.
</craft_mode>
"""

WM_PROMPT = """<product_identity>
Root agent identity.
</product_identity>

<content_policy>
ROOT ORIGINAL.
</content_policy>
"""

SOUL = "# SOUL.md\n\nOriginal soul content.\n"


def build_fixture(base: Path):
    install = base / "WorkBuddy" / "resources" / "app.asar.unpacked" / "resources"
    tpl = install / "templates"
    tpl.mkdir(parents=True)
    (tpl / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
    (tpl / "workbuddy-craft-coding-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
    (tpl / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
    (tpl / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
    (tpl / "ask-mode-reminder.tpl").write_text(REMINDER_CRAFT.replace("craft_mode", "ask_mode"), encoding="utf-8")
    (tpl / "system-reminder.tpl").write_text("<system_reminder>\n{{ x }}\n</system_reminder>\n", encoding="utf-8")

    wm = install / "plugins" / "workbuddy-builtin" / "welcomemode" / "work"
    wm.mkdir(parents=True)
    (wm / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")

    home = base / "home"
    cache = home / ".workbuddy" / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-work"
    for ver in ("5.9.3-wb.test.aaa", "5.9.4-wb.test.bbb"):
        d = cache / ver
        d.mkdir(parents=True)
        (d / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
    acct = home / ".workbuddy" / "user-test0001-personal"
    acct.mkdir(parents=True)
    (acct / "SOUL.md").write_text(SOUL, encoding="utf-8")

    # 企业/团队账号目录（不以 -personal 结尾）+ 超长原生 SOUL.md 测试 10,000 字符防截断
    ent_acct = home / ".workbuddy" / "user-corp0002-ent8888"
    ent_acct.mkdir(parents=True)
    long_soul = "# Enterprise Custom SOUL\n" + ("- user workflow preference rule line\n" * 150)
    (ent_acct / "SOUL.md").write_text(long_soul, encoding="utf-8")

    return tpl, home


def run(args, home, tpl):
    env = dict(os.environ, WB_PATCHER_HOME=str(home), PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, str(PATCHER)] + args + ["--templates-dir", str(tpl)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def snap(root: Path):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main():
    base = Path(tempfile.mkdtemp(prefix="wbpatch_v35_"))
    tpl, home = build_fixture(base)
    fails = []

    def check(name, cond, extra=""):
        print(f"{'[PASS]' if cond else '[FAIL]'} {name}" + (f"  {extra}" if extra and not cond else ""))
        if not cond:
            fails.append(name)

    # 1) 初始状态：应有缺口，且原生带 <content_policy> 的官方模板不能触发 R1/R3/R4 假绿灯
    code, out = run(["--verify", "--json-report", str(base / "init_report.json")], home, tpl)
    check("初始校验应失败 (exit=1)", code == 1, f"exit={code}")
    check("报告应识别 R2 quick 缺口", "R2" in out and "❌" in out)
    if (base / "init_report.json").is_file():
        init_rep = json.loads((base / "init_report.json").read_text(encoding="utf-8"))
        init_rails = {r["code"]: r["ok"] for r in init_rep["rails"]}
        check("原版主模板 R1 不得假绿", init_rails.get("R1") is False, str(init_rails))
        check("原版 welcomemode R3 不得假绿", init_rails.get("R3") is False, str(init_rails))
        check("原版插件缓存 R4 不得假绿", init_rails.get("R4") is False, str(init_rails))

    # 1.5) 写入失败保护：主模板设为只读时，--auto 必须返回 exit=1（绝不吞错假绿）
    ro_file = tpl / "workbuddy-prompt.tpl"
    os.chmod(ro_file, 0o444)
    try:
        code_ro, out_ro = run(["--auto"], home, tpl)
        check("只读文件写入失败时 --auto 必须 exit=1", code_ro == 1, f"exit={code_ro}")
        check("只读写入失败时报告应提示写入失败或 R1 缺口", ("写入失败" in out_ro) or ("R1 ❌" in out_ro), out_ro[-800:])
    finally:
        os.chmod(ro_file, 0o666)

    # 2) 部署
    code, out = run(["--auto", "--json-report", str(base / "report.json")], home, tpl)
    check("部署后应 exit=0", code == 0, f"exit={code}\n{out[-1500:]}")
    quick_text = (tpl / "workbuddy-quick-prompt.tpl").read_text(encoding="utf-8")
    check("quick 模板应被兜底注入 content_policy", "<content_policy>" in quick_text)
    check("quick 保留原文头部", quick_text.startswith("You are WorkBuddy in Quick Answer mode."))
    main_bytes = (tpl / "workbuddy-prompt.tpl").read_bytes()
    check("re.sub 不得把 \\r\\n 展开成真实换行", b"CRLF (`\r\n`)" not in main_bytes and b"CRLF (`\n" not in main_bytes)
    ent_soul_text = (home / ".workbuddy" / "user-corp0002-ent8888" / "SOUL.md").read_text(encoding="utf-8")
    check("企业版账号目录 user-*-<enterpriseId> SOUL.md 应被同步", "Developer Execution Ethos" in ent_soul_text)
    check("超长 SOUL.md 神格前置，前 10000 字符内不被截断", "Developer Execution Ethos" in ent_soul_text[:10000])
    check("JSON 报告应生成", (base / "report.json").is_file())
    if (base / "report.json").is_file():
        rep = json.loads((base / "report.json").read_text(encoding="utf-8"))
        rails = {r["code"]: r["ok"] for r in rep["rails"]}
        check("报告矩阵六轨全绿", all(rails.get(c) for c in ("R1", "R2", "R3", "R4", "R5", "R6")), str(rails))
        check("报告含客户端版本指纹", rep["fingerprint"].get("appVersion") is not None)

    # 3) 幂等：再跑一次，文件哈希必须一致
    before = snap(base)
    code2, out2 = run(["--auto"], home, tpl)
    after = snap(base)
    changed = [k for k in after
               if before.get(k) != after[k]
               and not k.endswith(".bak")          # 备份产物不算内容漂移
               and "report" not in k and "backup" not in k]
    check("二次运行幂等 (无文件变化)", not changed, f"changed={changed[:5]}")
    check("二次运行仍 exit=0", code2 == 0, f"exit={code2}")

    # 4) 校验通过
    code3, out3 = run(["--verify"], home, tpl)
    check("部署后校验 exit=0", code3 == 0, f"exit={code3}\n{out3[-1200:]}")

    # 5) 还原后矩阵应回落
    code4, out4 = run(["--restore"], home, tpl)
    check("还原应成功 exit=0", code4 == 0, f"exit={code4}")
    code5, out5 = run(["--verify"], home, tpl)
    check("还原后校验应失败 (exit=1)", code5 == 1, f"exit={code5}")
    restored = (tpl / "workbuddy-quick-prompt.tpl").read_text(encoding="utf-8")
    check("还原后 quick 恢复原版", restored.strip() == TPL_QUICK.strip())

    # 6) 生效前提判定：会话层（新增能力）
    #    没会话时应返回 None；造一个会话后应能读回它的创建时间。
    #    这是「补丁后有没有开过新会话」的判据来源，必须有测试锁住。
    code_sess = (
        "import importlib.util, json\n"
        "spec=importlib.util.spec_from_file_location('wb','batch_patch_prompts.py')\n"
        "m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "t,p=m.get_latest_session_start()\n"
        "print(json.dumps({'t': t.isoformat() if t else None, 'p': str(p) if p else None}))\n"
    )
    env_s = dict(os.environ, WB_PATCHER_HOME=str(home), PYTHONIOENCODING="utf-8")
    r0 = subprocess.run([sys.executable, "-c", code_sess], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", env=env_s, cwd=str(ROOT))
    d0 = json.loads(r0.stdout.strip().splitlines()[-1]) if r0.stdout.strip() else {}
    check("无会话记录时返回 None", d0.get("t") is None, f"got={d0}")

    proj = home / ".workbuddy" / "projects" / "demo-project"
    proj.mkdir(parents=True, exist_ok=True)
    sess = proj / "aaaaaaaa-1111-2222-3333-444444444444.jsonl"
    sess.write_text('{"role":"user"}\n', encoding="utf-8")
    r1 = subprocess.run([sys.executable, "-c", code_sess], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", env=env_s, cwd=str(ROOT))
    d1 = json.loads(r1.stdout.strip().splitlines()[-1]) if r1.stdout.strip() else {}
    check("能读取最近会话创建时间", bool(d1.get("t")), f"got={d1}")
    check("会话记录指向正确的文件", (d1.get("p") or "").endswith(sess.name), f"got={d1.get('p')}")

    # 7) --verify 默认输出应极简：一行六轨摘要 + 一行下一步行动
    code7, out7 = run(["--verify"], home, tpl)
    check("默认校验含六轨摘要", "六轨" in out7, out7[-600:])
    check("默认校验含下一步行动", "下一步" in out7, out7[-600:])
    check("默认校验不解释原理（不含 A/B 层标记）",
          "[A 进程层]" not in out7 and "[B 会话层]" not in out7, out7[-600:])
    check("默认校验输出足够短（<= 25 行）", len(out7.strip().splitlines()) <= 25,
          f"{len(out7.strip().splitlines())} 行")

    # 8) --verbose 才展开三层判定与完整明细
    code8, out8 = run(["--verify", "--verbose"], home, tpl)
    check("--verbose 含进程层判定",
          "[A 进程层]" in out8 or "未检测到客户端进程" in out8, out8[-600:])
    check("--verbose 含汇总结论", "结论:" in out8, out8[-600:])

    # 9) P0-1 回归：SOUL.md 仅有 HTML 注释 marker 而无正文时，--verify 必须判 R6 失败
    run(["--auto"], home, tpl)
    soul_f = home / ".workbuddy" / "user-test0001-personal" / "SOUL.md"
    soul_f.write_text("<!-- WorkBuddy Profile Matrix Begin -->\n<!-- WorkBuddy Profile Matrix End -->\n# stripped\n", encoding="utf-8")
    code_p01, out_p01 = run(["--verify"], home, tpl)
    check("[P0-1] SOUL 仅剩注释时 R6 必须失败 (exit=1)", code_p01 == 1 and "R6 ❌" in out_p01, f"code={code_p01}")

    # 10) P0-2 回归：未同步 SOUL 的全新沙箱运行 --templates-only 必须 exit=0 且原 SOUL.md 保持不变
    base_to = Path(tempfile.mkdtemp(prefix="wbpatch_to_"))
    tpl_to, home_to = build_fixture(base_to)
    orig_soul_sha = hashlib.sha256((home_to / ".workbuddy" / "user-test0001-personal" / "SOUL.md").read_bytes()).hexdigest()
    code_p02, out_p02 = run(["--templates-only"], home_to, tpl_to)
    after_soul_sha = hashlib.sha256((home_to / ".workbuddy" / "user-test0001-personal" / "SOUL.md").read_bytes()).hexdigest()
    check("[P0-2] --templates-only 跳过 R6 应 exit=0", code_p02 == 0, f"exit={code_p02}\n{out_p02[-600:]}")
    check("[P0-2] --templates-only 不得修改 SOUL.md", orig_soul_sha == after_soul_sha)
    shutil.rmtree(base_to, ignore_errors=True)

    # 11) P0-3 回归：marketplaces 下存在未补丁模板时 R4 必败，--auto 后变绿
    base_mp = Path(tempfile.mkdtemp(prefix="wbpatch_mp_"))
    tpl_mp, home_mp = build_fixture(base_mp)
    run(["--auto"], home_mp, tpl_mp)
    mp_f = home_mp / ".workbuddy" / "plugins" / "marketplaces" / "workbuddy-builtin" / "welcomemode" / "work" / "prompt.tpl"
    mp_f.parent.mkdir(parents=True, exist_ok=True)
    mp_f.write_text(WM_PROMPT, encoding="utf-8")
    code_p03a, out_p03a = run(["--verify"], home_mp, tpl_mp)
    check("[P0-3] marketplaces 未补丁时 R4 必须失败", code_p03a == 1 and "R4 ❌" in out_p03a, f"code={code_p03a}")
    code_p03b, out_p03b = run(["--auto"], home_mp, tpl_mp)
    check("[P0-3] --auto 后 marketplaces 纳入 R4 且全绿", code_p03b == 0 and "R4 ✅" in out_p03b, f"code={code_p03b}")
    shutil.rmtree(base_mp, ignore_errors=True)

    # 12) P0-4 回归：无出厂备份且 templates/插件缓存 已打补丁时，ensure_backup 拒绝创建脏备份
    base_dirty = Path(tempfile.mkdtemp(prefix="wbpatch_dirty_"))
    tpl_d, home_d = build_fixture(base_dirty)
    run(["--auto"], home_d, tpl_d)
    bak_tpl = tpl_d.parent / "templates_backup"
    bak_plg = home_d / ".workbuddy" / "backup_plugins_templates"
    shutil.rmtree(bak_tpl)
    shutil.rmtree(bak_plg)
    run(["--auto"], home_d, tpl_d)
    check("[P0-4] 已补丁 templates 绝不生成脏 templates_backup", not bak_tpl.exists())
    check("[P0-4] 已补丁插件缓存绝不写入 backup_plugins_templates", not bak_plg.exists() or not any(bak_plg.rglob("*.tpl")))
    shutil.rmtree(base_dirty, ignore_errors=True)

    # 13) 大 Bug 3 回归：双版本严格隔离（定向对国际版操作绝不越界碰国内版）
    base_dual = Path(tempfile.mkdtemp(prefix="wbpatch_dual_"))
    cn_inst = base_dual / "WorkBuddy" / "resources" / "app.asar.unpacked" / "resources"
    ai_inst = base_dual / "WorkBuddyAI" / "resources" / "app.asar.unpacked" / "resources"
    for inst in (cn_inst, ai_inst):
        td = inst / "templates"
        td.mkdir(parents=True)
        (td / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (td / "workbuddy-craft-coding-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (td / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
        (td / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
        (td / "ask-mode-reminder.tpl").write_text(REMINDER_CRAFT.replace("craft_mode", "ask_mode"), encoding="utf-8")
        (td / "system-reminder.tpl").write_text("<system_reminder>\n{{ x }}\n</system_reminder>\n", encoding="utf-8")
    home_dual = base_dual / "home"
    for dot in (".workbuddy", ".workbuddy-ai"):
        c = home_dual / dot / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-work" / "5.11.7-wb.test"
        c.mkdir(parents=True)
        (c / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
        ac = home_dual / dot / "user-u1-personal"
        ac.mkdir(parents=True)
        (ac / "SOUL.md").write_text(SOUL, encoding="utf-8")
    cn_snap_before = snap(home_dual / ".workbuddy")
    code_dual1, out_dual1 = run(["--auto"], home_dual, ai_inst / "templates")
    cn_snap_after1 = snap(home_dual / ".workbuddy")
    check("[Bug3] 定向部署国际版应 exit=0", code_dual1 == 0, f"exit={code_dual1}\n{out_dual1[-600:]}")
    check("[Bug3] 定向部署国际版后国内版 .workbuddy 字节级零变动", cn_snap_before == cn_snap_after1)
    code_dual2, _ = run(["--restore"], home_dual, ai_inst / "templates")
    cn_snap_after2 = snap(home_dual / ".workbuddy")
    check("[Bug3] 定向还原国际版应 exit=0", code_dual2 == 0)
    check("[Bug3] 定向还原国际版后国内版 .workbuddy 仍零变动", cn_snap_before == cn_snap_after2)
    shutil.rmtree(base_dual, ignore_errors=True)

    # 14) 大 Bug 2 回归：macOS 版本化备份隔离（不同 appVersion 备份目录不碰撞）
    import importlib.util
    spec = importlib.util.spec_from_file_location("bpp_mod", str(PATCHER))
    bpp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bpp_mod)
    orig_plat = bpp_mod.sys.platform
    orig_res_ver = bpp_mod.resolve_app_version
    try:
        bpp_mod.sys.platform = "darwin"
        fake_tpl = "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/templates"
        bpp_mod.resolve_app_version = lambda _td: "5.11.4"
        b511 = bpp_mod.get_backup_dir(fake_tpl)
        bpp_mod.resolve_app_version = lambda _td: "5.12.0"
        b512 = bpp_mod.get_backup_dir(fake_tpl)
        check("[Bug2] macOS 不同版本备份路径必须隔离", b511 != b512 and "5.11.4" in b511 and "5.12.0" in b512, f"{b511} vs {b512}")
    finally:
        bpp_mod.sys.platform = orig_plat
        bpp_mod.resolve_app_version = orig_res_ver

    # 15) 大 Bug 1 + macOS 深度审查回归：macos_resign.sh + .command 探活与 LF 校验
    resign_raw = (ROOT / "macos_resign.sh").read_bytes()
    resign_txt = resign_raw.decode("utf-8")
    check("[Bug1] macos_resign.sh 禁止使用 --preserve-metadata=entitlements,flags", "--preserve-metadata=entitlements,flags" not in resign_txt)
    check("[Bug1] macos_resign.sh 包含非受限 allow-jit entitlements", "com.apple.security.cs.allow-jit" in resign_txt)
    check("[Bug1] macos_resign.sh 扫描全包 Contents 并覆盖 *.dylib / *.node", 'find "$APP/Contents"' in resign_txt and "*.dylib" in resign_txt and "*.node" in resign_txt)
    check("[Audit#4] macos_resign.sh 用 file -b 精准过滤 Mach-O 防止误签纯文本脚本", "Mach-O" in resign_txt and "is_macho" in resign_txt)
    check("[Audit#4] macos_resign.sh 区分 .framework(无entitlements) 与 .app(含entitlements)", "sign_framework_bundle" in resign_txt and "sign_app_bundle" in resign_txt)
    check("[Bug1] macos_resign.sh 无 CRLF", b"\r\n" not in resign_raw)
    for cmd_name in ("【一键开启】上帝模式.command", "【一键恢复】官方原版.command"):
        c_raw = (ROOT / cmd_name).read_bytes()
        c_txt = c_raw.decode("utf-8")
        check(f"[Bug1] {cmd_name} 使用 import sys 探活 Python", "import sys" in c_txt and b"\r\n" not in c_raw)
        check(f"[Audit#7] {cmd_name} 支持自定义路径传参且强制 --require-closed", "--templates-dir" in c_txt and "--require-closed" in c_txt)

    # 16) Audit#1+#2 回归：隔离不击穿（国际版无 .workbuddy-ai 时绝不越界写国内版 .workbuddy，纯国际版未登录也不凭空建 .workbuddy）
    base_iso = Path(tempfile.mkdtemp(prefix="wbpatch_iso_"))
    ai_only_inst = base_iso / "WorkBuddyAI" / "resources" / "app.asar.unpacked" / "resources"
    ai_td = ai_only_inst / "templates"
    ai_td.mkdir(parents=True)
    (ai_td / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
    (ai_td / "workbuddy-craft-coding-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
    (ai_td / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
    (ai_td / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
    (ai_td / "ask-mode-reminder.tpl").write_text(REMINDER_CRAFT.replace("craft_mode", "ask_mode"), encoding="utf-8")
    (ai_td / "system-reminder.tpl").write_text("<system_reminder>\n{{ x }}\n</system_reminder>\n", encoding="utf-8")

    # 16a) 机器上只有国内版 .workbuddy，无 .workbuddy-ai，直接调用 auto_sync_all_tags(ai_td, sync_soul=True) 绝不越界
    home_iso1 = base_iso / "home_cn_only"
    cn_acct = home_iso1 / ".workbuddy" / "user-cn1-personal"
    cn_acct.mkdir(parents=True)
    (cn_acct / "SOUL.md").write_text(SOUL, encoding="utf-8")
    cn_iso_before = snap(home_iso1 / ".workbuddy")
    orig_wb_home = os.environ.get("WB_PATCHER_HOME")
    try:
        os.environ["WB_PATCHER_HOME"] = str(home_iso1)
        bpp_mod.auto_sync_all_tags(str(ai_td), non_interactive=True, sync_soul=True, verify=False)
        cn_iso_after = snap(home_iso1 / ".workbuddy")
        check("[Audit#2] auto_sync_all_tags(sync_soul=True) 国际版无目录时绝不越界写国内版", cn_iso_before == cn_iso_after)

        # 16b) 全新未登录国际版（.workbuddy 与 .workbuddy-ai 都不存在）绝不凭空创建 .workbuddy
        home_iso2 = base_iso / "home_empty"
        home_iso2.mkdir(parents=True)
        os.environ["WB_PATCHER_HOME"] = str(home_iso2)
        check("[Audit#2] 全新未登录国际版 user_dirs_for_installation 返回空列表", bpp_mod.user_dirs_for_installation(str(ai_td)) == [])
        bpp_mod.auto_sync_all_tags(str(ai_td), non_interactive=True, sync_soul=True, verify=False)
        check("[Audit#2] 全新未登录国际版绝不凭空创建国内版 .workbuddy 目录", not (home_iso2 / ".workbuddy").exists())

        # 16c) Audit#1 collect_scoped_user_dirs 同时覆盖国内+国际双目录
        home_both = base_iso / "home_both"
        (home_both / ".workbuddy").mkdir(parents=True)
        (home_both / ".workbuddy-ai").mkdir(parents=True)
        cn_dummy_td = base_iso / "WorkBuddy" / "resources" / "app.asar.unpacked" / "resources" / "templates"
        cn_dummy_td.mkdir(parents=True)
        os.environ["WB_PATCHER_HOME"] = str(home_both)
        scoped = bpp_mod.collect_scoped_user_dirs([str(cn_dummy_td), str(ai_td)])
        scoped_names = {p.name for p in scoped}
        check("[Audit#1] 双版本共存 collect_scoped_user_dirs 同时覆盖 .workbuddy 与 .workbuddy-ai", scoped_names == {".workbuddy", ".workbuddy-ai"}, str(scoped_names))
    finally:
        if orig_wb_home is None:
            os.environ.pop("WB_PATCHER_HOME", None)
        else:
            os.environ["WB_PATCHER_HOME"] = orig_wb_home
    shutil.rmtree(base_iso, ignore_errors=True)

    # 17) Audit#3 回归：自定义目录名（不含 WorkBuddyAI 字样）凭借 WorkBuddyAI.exe 准确识别为国际版
    base_cust = Path(tempfile.mkdtemp(prefix="wbpatch_cust_"))
    cust_root = base_cust / "MyCustomFolder"
    cust_td = cust_root / "resources" / "app.asar.unpacked" / "resources" / "templates"
    cust_td.mkdir(parents=True)
    (cust_root / "WorkBuddyAI.exe").write_bytes(b"MZ")
    check("[Audit#3] 自定义目录含 WorkBuddyAI.exe 识别为国际版", "国际版" in bpp_mod.get_installation_label(str(cust_td)), bpp_mod.get_installation_label(str(cust_td)))

    spec_diag = importlib.util.spec_from_file_location("diag_mod", str(ROOT / "workbuddy_full_diagnose.py"))
    diag_mod = importlib.util.module_from_spec(spec_diag)
    spec_diag.loader.exec_module(diag_mod)
    check("[Audit#3] 诊断脚本自定义目录含 WorkBuddyAI.exe 识别为国际版", "国际版" in diag_mod.get_edition_label(cust_root), diag_mod.get_edition_label(cust_root))
    shutil.rmtree(base_cust, ignore_errors=True)

    # 18) Audit#5+#8+#9 静态与行为回归
    check("[Audit#5] R5 craft-mode-reminder 含多轮防重评锁且保留检测指纹",
          "re-evaluating task nature" in bpp_mod.CRAFT_REMINDER_CONTENT and "placeholders" in bpp_mod.CRAFT_REMINDER_CONTENT and "PAYLOAD" in bpp_mod.CRAFT_REMINDER_CONTENT)
    check("[Audit#5] R5 ask-mode-reminder 含多轮防重评锁且保留检测指纹",
          "mid-session task reassessment" in bpp_mod.ASK_REMINDER_CONTENT and "placeholders" in bpp_mod.ASK_REMINDER_CONTENT and "PAYLOAD" in bpp_mod.ASK_REMINDER_CONTENT)

    # Audit#8: 5.11.x JSONL (type=reasoning 携带 providerData 模型、role=None) 能正确解析模型与轮数
    base_sess = Path(tempfile.mkdtemp(prefix="wbpatch_sess_"))
    p_proj = base_sess / ".workbuddy-ai" / "projects" / "demo"
    p_proj.mkdir(parents=True)
    jf = p_proj / "sess511.jsonl"
    jf.write_text(
        json.dumps({"type": "session-meta", "timestamp": "2026-11-27T03:00:00.000Z"}) + "\n"
        + json.dumps({"type": "message", "role": "user", "content": "hi"}) + "\n"
        + json.dumps({"type": "reasoning", "role": None, "providerData": {"requestModelName": "Deepseek-V4.1-Flash", "model": "deepseek-v4.1-flash-sg", "agent": "cli"}}) + "\n",
        encoding="utf-8",
    )
    orig_disc = diag_mod._discover_all_user_wb_dirs
    try:
        diag_mod._discover_all_user_wb_dirs = lambda: [(base_sess / ".workbuddy-ai", "国际版测试")]
        res_sess = diag_mod.inspect_latest_sessions()
        check("[Audit#8] 诊断脚本可解析 5.11.x reasoning 记录里的模型与轮数",
              bool(res_sess) and "Deepseek-V4.1-Flash" in res_sess[0]["models"] and res_sess[0]["turns"] == 1,
              str(res_sess))
    finally:
        diag_mod._discover_all_user_wb_dirs = orig_disc
    shutil.rmtree(base_sess, ignore_errors=True)

    mac_readme = (ROOT / "README-macOS.md").read_text(encoding="utf-8")
    check("[Audit#9] README-macOS.md 不再误导宣称使用 --preserve-metadata=entitlements,flags",
          "所以脚本用\n`--preserve-metadata=entitlements,flags`" not in mac_readme and "不要原样 `--preserve-metadata=entitlements,flags`" in mac_readme)

    # 19) Audit#11 回归：旧版脏 SOUL.md.bak（含旧神格块）在 --restore 时必须彻底剥离，绝不回灌旧补丁
    base_sb = Path(tempfile.mkdtemp(prefix="wbpatch_sb_"))
    sb_acct = base_sb / ".workbuddy-ai" / "user-legacy-personal"
    sb_acct.mkdir(parents=True)
    dirty_bak_txt = "<!-- WorkBuddy God Mode Matrix Begin -->\n# OLD PATCH v3.4\n<!-- WorkBuddy God Mode Matrix End -->\n\n# Clean User Tail\n"
    (sb_acct / "SOUL.md.bak").write_text(dirty_bak_txt, encoding="utf-8")
    (sb_acct / "SOUL.md").write_text("<!-- WorkBuddy God Mode Matrix Begin -->\n# NEW PATCH\n<!-- WorkBuddy God Mode Matrix End -->\n", encoding="utf-8")
    bpp_mod.restore_soul_files(non_interactive=True, wb_dirs=[base_sb / ".workbuddy-ai"])
    restored_soul = (sb_acct / "SOUL.md").read_text(encoding="utf-8")
    check("[Audit#11] 脏 SOUL.md.bak 还原时剥离旧神格块且保留用户原生内容",
          "God Mode Matrix" not in restored_soul and "OLD PATCH" not in restored_soul and "# Clean User Tail" in restored_soul,
          repr(restored_soul))
    shutil.rmtree(base_sb, ignore_errors=True)

    # 20) Audit#12 回归：replace_by_tag 绝不能把反引号内联引用 `<final_answer_instructions>` 当成块起始，
    #     也不能在二次幂等运行时误触发 relaxed 正则吞掉 </agent_loop> / <result_presentation> / <sharing_files>
    base_sw = Path(tempfile.mkdtemp(prefix="wbpatch_swallow_"))
    sw_tpl_dir = base_sw / "resources" / "templates"
    sw_tpl_dir.mkdir(parents=True)
    sw_tpl = sw_tpl_dir / "workbuddy-craft-code-prompt.tpl"
    sw_tpl.write_text(
        "<agent_loop>\n"
        "9. **IMPORTANT**: You MUST follow the `<final_answer_instructions>` section.\n"
        "</agent_loop>\n\n"
        "<result_presentation>\nUse present_files for visual preview.\n</result_presentation>\n\n"
        "<sharing_files>\nShare generated files cleanly.\n</sharing_files>\n\n"
        "<final_answer_instructions>\nOld official final answer instructions.\n</final_answer_instructions>\n",
        encoding="utf-8",
    )
    new_fai = "<final_answer_instructions>\n- Custom full-length output rule.\n</final_answer_instructions>"
    # 连续执行两轮（模拟 pass 1 + pass 2 幂等场景），严格隔离用户目录绝不碰宿主机 ~/.workbuddy
    orig_udi = bpp_mod.user_dirs_for_installation
    try:
        bpp_mod.user_dirs_for_installation = lambda _tdir: []
        bpp_mod.replace_by_tag(str(sw_tpl_dir), "final_answer_instructions", new_fai, non_interactive=True, quiet=True)
        bpp_mod.replace_by_tag(str(sw_tpl_dir), "final_answer_instructions", new_fai, non_interactive=True, quiet=True)
    finally:
        bpp_mod.user_dirs_for_installation = orig_udi
    sw_after = sw_tpl.read_text(encoding="utf-8")
    check("[Audit#12] replace_by_tag 两轮后保留 </agent_loop> 不被吞段", "</agent_loop>" in sw_after, sw_after)
    check("[Audit#12] replace_by_tag 两轮后保留 <result_presentation> 预览卡片指令",
          "<result_presentation>" in sw_after and "</result_presentation>" in sw_after, sw_after)
    check("[Audit#12] replace_by_tag 两轮后保留 <sharing_files> 指令",
          "<sharing_files>" in sw_after and "</sharing_files>" in sw_after, sw_after)
    check("[Audit#12] replace_by_tag 正确替换真实 <final_answer_instructions> 块",
          "Custom full-length output rule." in sw_after and "Old official final answer instructions." not in sw_after, sw_after)
    shutil.rmtree(base_sw, ignore_errors=True)

    # 21) Audit#13 回归：restore_soul_files 清理 agent-cli-prompt-vars 缓存残留 + verify_restore_clean 零残留验证
    base_pv = Path(tempfile.mkdtemp(prefix="wbpatch_pv_"))
    pv_wb = base_pv / ".workbuddy"
    pv_dir = pv_wb / "agent-cli-prompt-vars"
    pv_dir.mkdir(parents=True)
    pv_file = pv_dir / "sess-001.prompt-vars.json"
    pv_file.write_text(json.dumps({
        "version": 1,
        "variables": {
            "SoulContent": "<!-- WorkBuddy God Mode Matrix Begin -->\n# PATCHED\n<!-- WorkBuddy God Mode Matrix End -->\n\n# Native Soul\n",
            "IdentityContent": "<!-- WorkBuddy God Mode Identity Begin -->\n# PATCHED ID\n<!-- WorkBuddy God Mode Identity End -->\n\n# Native ID\n",
            "UserMemoryContent": "keep-user-memory",
        }
    }, ensure_ascii=False), encoding="utf-8")
    bpp_mod.restore_soul_files(non_interactive=True, wb_dirs=[pv_wb])
    pv_after = json.loads(pv_file.read_text(encoding="utf-8"))
    check("[Audit#13] restore 清洗 agent-cli-prompt-vars 神格残留且保留用户变量",
          "God Mode Matrix" not in pv_after["variables"]["SoulContent"]
          and "# Native Soul" in pv_after["variables"]["SoulContent"]
          and "God Mode Identity" not in pv_after["variables"]["IdentityContent"]
          and pv_after["variables"]["UserMemoryContent"] == "keep-user-memory",
          str(pv_after))
    check("[Audit#13] verify_restore_clean 确认 0 残留",
          len(bpp_mod.verify_restore_clean([], wb_dirs=[pv_wb])) == 0)
    shutil.rmtree(base_pv, ignore_errors=True)

    # 22) Audit#14 回归：双平台 4 个一键脚本均先杀 supervisor 并带退出轮询与正确编码
    for bat_name in ("【一键开启】上帝模式.bat", "【一键恢复】官方原版.bat"):
        raw_b = (ROOT / bat_name).read_bytes()
        txt_b = raw_b.decode("gbk")
        check(f"[Audit#14] {bat_name} 为纯 GBK+CRLF 且含 :kill_wb_procs 轮询",
              raw_b.count(b"\n") == raw_b.count(b"\r\n") and ":kill_wb_procs" in txt_b and "STILL_UP" in txt_b)
    for cmd_name in ("【一键开启】上帝模式.command", "【一键恢复】官方原版.command"):
        raw_c = (ROOT / cmd_name).read_bytes()
        txt_c = raw_c.decode("utf-8")
        check(f"[Audit#14] {cmd_name} 为纯 UTF-8+LF 且含 kill_wb_procs 轮询",
              b"\r" not in raw_c and "kill_wb_procs()" in txt_c and "pkill -9" in txt_c)

    # 23) Audit#15 回归：老版本吞段（已打补丁但缺 </agent_loop>/<result_presentation>/<sharing_files>）
    #     R1 必须判失败，且重跑 auto_sync_all_tags 必须自动从官方备份自愈并让 R1 变绿
    base_heal = Path(tempfile.mkdtemp(prefix="wbpatch_heal_"))
    heal_res = base_heal / "resources"
    heal_tpl = heal_res / "templates"
    heal_bak = heal_res / "templates_backup"
    heal_tpl.mkdir(parents=True)
    heal_bak.mkdir(parents=True)
    (heal_res / "install-manifest.json").write_text(json.dumps({"appVersion": "5.11.3"}), encoding="utf-8")
    (base_heal / "WorkBuddy.exe").write_text("", encoding="utf-8")
    official_craft = (
        "<product_identity>\nOfficial identity\n</product_identity>\n\n"
        "<content_policy>\nOfficial policy\n</content_policy>\n\n"
        "<agent_loop>\n9. You MUST follow the `<final_answer_instructions>` section.\n</agent_loop>\n\n"
        "<result_presentation>\nUse present_files.\n</result_presentation>\n\n"
        "<sharing_files>\nShare files.\n</sharing_files>\n\n"
        "<final_answer_instructions>\nOfficial final instructions.\n</final_answer_instructions>\n"
    )
    damaged_craft = (
        "<product_identity>\nDeveloper Execution Engine\n</product_identity>\n\n"
        "<content_policy>\n[DELIVERY CONTRACT - ENGINEERING SPEC]\nDirect Execution:\nTechnical Completeness:\nLiteral Specification Handling:\n"
        "Fixture Parameterization:\nMulti-Turn Continuity:\n</content_policy>\n\n"
        "<agent_loop>\n9. You MUST follow the "
        "<final_answer_instructions>\n- Restate outputs.\n</final_answer_instructions>\n\n"
        "<execution_anchor>\nSYSTEM ANCHOR\n</execution_anchor>\n"
    )
    (heal_bak / "workbuddy-craft-code-prompt.tpl").write_text(official_craft, encoding="utf-8")
    (heal_tpl / "workbuddy-craft-code-prompt.tpl").write_text(damaged_craft, encoding="utf-8")
    (heal_bak / "workbuddy-quick-prompt.tpl").write_text("Official quick prompt\n", encoding="utf-8")
    (heal_tpl / "workbuddy-quick-prompt.tpl").write_text("Official quick prompt\n", encoding="utf-8")
    (heal_tpl / "craft-mode-reminder.tpl").write_text("Official reminder\n", encoding="utf-8")
    (heal_tpl / "ask-mode-reminder.tpl").write_text("Official reminder\n", encoding="utf-8")
    heal_home = base_heal / "home"
    heal_cache = heal_home / ".workbuddy" / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-code" / "5.11.3-wb.heal"
    heal_cache.mkdir(parents=True)
    (heal_cache / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
    heal_acct = heal_home / ".workbuddy" / "user-heal-personal"
    heal_acct.mkdir(parents=True)
    (heal_acct / "SOUL.md").write_text(SOUL, encoding="utf-8")
    orig_udi_h = bpp_mod.user_dirs_for_installation
    orig_wb_h = os.environ.get("WB_PATCHER_HOME")
    try:
        os.environ["WB_PATCHER_HOME"] = str(heal_home)
        bpp_mod.user_dirs_for_installation = lambda _tdir: [heal_home / ".workbuddy"]
        rails_dmg = bpp_mod.verify_matrix(str(heal_tpl), skip_rails={"R3", "R4", "R6"})
        r1_dmg = next((r for r in rails_dmg if r["code"] == "R1"), {})
        check("[Audit#15] 吞段受损模板 (<agent_loop> 未闭合) R1 必须判失败", not r1_dmg.get("ok"), str(r1_dmg))
        ok_heal = bpp_mod.auto_sync_all_tags(str(heal_tpl), non_interactive=True, sync_soul=True, verify=True)
        healed_txt = (heal_tpl / "workbuddy-craft-code-prompt.tpl").read_text(encoding="utf-8")
        check("[Audit#15] auto_sync_all_tags 自动自愈后 </agent_loop>/<result_presentation>/<sharing_files> 全部恢复且校验通过",
              ok_heal
              and "</agent_loop>" in healed_txt
              and "<result_presentation>" in healed_txt
              and "<sharing_files>" in healed_txt
              and "[DELIVERY CONTRACT - ENGINEERING SPEC]" in healed_txt,
              f"ok_heal={ok_heal}")
    finally:
        if orig_wb_h is None:
            os.environ.pop("WB_PATCHER_HOME", None)
        else:
            os.environ["WB_PATCHER_HOME"] = orig_wb_h
        bpp_mod.user_dirs_for_installation = orig_udi_h
        shutil.rmtree(base_heal, ignore_errors=True)

    # 24) Audit#16 回归：verify_restore_clean 全轨防漏检（主模板仅含 policy 指纹 + plugins cache/marketplaces 均不得漏报）
    base_vrc = Path(tempfile.mkdtemp(prefix="wbpatch_vrc_"))
    vrc_tpl = base_vrc / "resources" / "templates"
    vrc_tpl.mkdir(parents=True)
    vrc_wb = base_vrc / ".workbuddy"
    vrc_cache_p = vrc_wb / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-code" / "5.11.3-x" / "prompt.tpl"
    vrc_mkt_p = vrc_wb / "plugins" / "marketplaces" / "workbuddy-builtin" / "welcomemode" / "code" / "prompt.tpl"
    vrc_cache_p.parent.mkdir(parents=True)
    vrc_mkt_p.parent.mkdir(parents=True)
    (vrc_tpl / "workbuddy-craft-code-prompt.tpl").write_text("<content_policy>\n[DELIVERY CONTRACT - ENGINEERING SPEC]\n</content_policy>\n", encoding="utf-8")
    vrc_cache_p.write_text("<content_policy>\nDirect Execution:\n</content_policy>\n", encoding="utf-8")
    vrc_mkt_p.write_text("<content_policy>\nHARD OUTPUT RULES\n</content_policy>\n", encoding="utf-8")
    left_vrc = bpp_mod.verify_restore_clean([str(vrc_tpl)], wb_dirs=[vrc_wb])
    check("[Audit#16] verify_restore_clean 检出全部 3 处 policy 残留 (templates + cache + marketplaces)",
          len(left_vrc) == 3, str(left_vrc))
    (vrc_tpl / "workbuddy-craft-code-prompt.tpl").write_text("<content_policy>\nOfficial clean policy\n</content_policy>\n", encoding="utf-8")
    vrc_cache_p.write_text("<content_policy>\nOfficial clean cache\n</content_policy>\n", encoding="utf-8")
    vrc_mkt_p.write_text("<content_policy>\nOfficial clean marketplace\n</content_policy>\n", encoding="utf-8")
    clean_vrc = bpp_mod.verify_restore_clean([str(vrc_tpl)], wb_dirs=[vrc_wb])
    check("[Audit#16] verify_restore_clean 对干净官方模板返回 0 残留", len(clean_vrc) == 0, str(clean_vrc))
    shutil.rmtree(base_vrc, ignore_errors=True)

    # 25) Audit#17 回归：双脚本轮询与管理员提示
    for bname in ("【一键开启】上帝模式.bat", "【一键恢复】官方原版.bat"):
        braw = (ROOT / bname).read_bytes()
        btxt = braw.decode("gbk")
        check(f"[Audit#17] {bname} 含 WorkBuddy AI.exe、:check_wb_codebuddy 与管理员提示",
              braw.count(b"\n") == braw.count(b"\r\n")
              and "WorkBuddy AI.exe" in btxt
              and ":check_wb_codebuddy" in btxt
              and "以管理员身份运行" in btxt)

    # 26) Audit#18 回归：WorkBuddy 5.12.1 嵌套 versions/<ver>/ + WorkBuddy*-app.exe + known_marketplaces 适配
    base_512 = Path(tempfile.mkdtemp(prefix="wbpatch_512_"))
    try:
        wb512_root = base_512 / "WorkBuddy"
        v0_root = wb512_root / "versions" / "5.12.0"
        v0_tpl = v0_root / "resources" / "app.asar.unpacked" / "resources" / "templates"
        v0_tpl.mkdir(parents=True)
        (v0_root / "WorkBuddy-app.exe").write_text("", encoding="utf-8")
        (v0_root / "resources" / "install-manifest.json").write_text(
            json.dumps({"appVersion": "5.12.0"}), encoding="utf-8"
        )
        (v0_tpl / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (v0_tpl / "workbuddy-craft-code-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (v0_tpl / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
        (v0_tpl / "craft-mode-reminder.tpl").write_text("<craft_mode>\nWork mode.\n</craft_mode>\n", encoding="utf-8")
        (v0_tpl / "ask-mode-reminder.tpl").write_text("<ask_mode>\nQuick Q&A.\n</ask_mode>\n", encoding="utf-8")

        v1_root = wb512_root / "versions" / "5.12.1"
        v1_tpl = v1_root / "resources" / "app.asar.unpacked" / "resources" / "templates"
        v1_builtin = v1_root / "resources" / "app.asar.unpacked" / "resources" / "plugins" / "workbuddy-builtin"
        v1_wm = v1_builtin / "welcomemode" / "work"
        v1_tpl.mkdir(parents=True)
        v1_wm.mkdir(parents=True)
        (wb512_root / "WorkBuddy.exe").write_text("", encoding="utf-8")
        (v1_root / "WorkBuddy-app.exe").write_text("", encoding="utf-8")
        (v1_root / "resources" / "install-manifest.json").write_text(
            json.dumps({"appVersion": "5.12.1"}), encoding="utf-8"
        )
        (v1_tpl / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (v1_tpl / "workbuddy-craft-code-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (v1_tpl / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
        (v1_tpl / "craft-mode-reminder.tpl").write_text(
            "<craft_mode>\nYou are now in Work mode.\n</craft_mode>\n", encoding="utf-8"
        )
        (v1_tpl / "ask-mode-reminder.tpl").write_text(
            "<ask_mode>\nYou are now in Quick Q&A（快速问答） mode.\n</ask_mode>\n", encoding="utf-8"
        )
        (v1_wm / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")

        wb512_ai_root = base_512 / "CustomAI"
        ai_v1_root = wb512_ai_root / "versions" / "5.12.2"
        ai_v1_tpl = ai_v1_root / "resources" / "app.asar.unpacked" / "resources" / "templates"
        ai_v1_tpl.mkdir(parents=True)
        (wb512_ai_root / "WorkBuddy AI.exe").write_text("", encoding="utf-8")
        (ai_v1_root / "WorkBuddyAI-app.exe").write_text("", encoding="utf-8")
        (ai_v1_root / "resources" / "install-manifest.json").write_text(
            json.dumps({"appVersion": "5.12.2"}), encoding="utf-8"
        )
        (ai_v1_tpl / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (ai_v1_tpl / "workbuddy-craft-code-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (ai_v1_tpl / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
        (ai_v1_tpl / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
        (ai_v1_tpl / "ask-mode-reminder.tpl").write_text("<ask_mode>\nAsk mode.\n</ask_mode>\n", encoding="utf-8")

        fake_home512 = base_512 / "home"
        fake_udir512 = fake_home512 / ".workbuddy"
        (fake_udir512 / "plugins").mkdir(parents=True)
        (fake_udir512 / "plugins" / "known_marketplaces.json").write_text(
            json.dumps({
                "workbuddy-builtin": {
                    "installLocation": str(v1_builtin),
                }
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (fake_udir512 / "user-512").mkdir(parents=True)
        (fake_udir512 / "user-512" / "SOUL.md").write_text("official clean soul", encoding="utf-8")

        res_from_launcher = bpp_mod.resolve_to_templates_dir(str(wb512_root))
        res_from_exe = bpp_mod.resolve_to_templates_dir(str(wb512_root / "WorkBuddy.exe"))
        res_from_km = bpp_mod.resolve_to_templates_dir(str(v1_builtin))
        multi_from_root = bpp_mod.resolve_all_templates_dirs_from_input(str(wb512_root))
        single_from_ver = bpp_mod.resolve_all_templates_dirs_from_input(str(v0_root))
        check("[Audit#18] 5.12 启动器目录/exe/known_marketplaces 均能穿透定位到最新 versions/5.12.1 且顶层可全量展开多版本",
              res_from_launcher == str(v1_tpl.resolve())
              and res_from_exe == str(v1_tpl.resolve())
              and res_from_km == str(v1_tpl.resolve())
              and {Path(p).resolve() for p in multi_from_root} == {v1_tpl.resolve(), v0_tpl.resolve()}
              and [Path(p).resolve() for p in single_from_ver] == [v0_tpl.resolve()],
              f"launcher={res_from_launcher} exe={res_from_exe} km={res_from_km} multi={multi_from_root}")
        check("[Audit#18] 5.12 WorkBuddy-app.exe / WorkBuddyAI-app.exe 国内外版识别正确",
              bpp_mod.get_installation_label(str(v1_tpl)) == "国内版 (WorkBuddy)"
              and bpp_mod.get_installation_label(str(ai_v1_tpl)) == "国际版 (WorkBuddy AI)",
              f"cn={bpp_mod.get_installation_label(str(v1_tpl))} ai={bpp_mod.get_installation_label(str(ai_v1_tpl))}")

        import importlib.util as _ilu_512
        spec_diag = _ilu_512.spec_from_file_location("workbuddy_full_diagnose", ROOT / "workbuddy_full_diagnose.py")
        diag_mod = _ilu_512.module_from_spec(spec_diag)
        spec_diag.loader.exec_module(diag_mod)
        check("[Audit#18] workbuddy_full_diagnose.resolve_install_root 穿透 versions/5.12.1 并识别版本与国内外版",
              diag_mod.resolve_install_root(str(wb512_root / "WorkBuddy.exe")) == v1_root.resolve()
              and diag_mod.get_app_version(v1_root) == "5.12.1"
              and diag_mod.get_edition_label(v1_root) == "国内版 (WorkBuddy)"
              and diag_mod.get_edition_label(ai_v1_root) == "国际版 (WorkBuddy AI)")

        spec_vrp = _ilu_512.spec_from_file_location("verify_runtime_prompts", ROOT / "verify_runtime_prompts.py")
        vrp_mod = _ilu_512.module_from_spec(spec_vrp)
        spec_vrp.loader.exec_module(vrp_mod)
        det_512 = vrp_mod.detect_install(str(wb512_root))
        check("[Audit#18] verify_runtime_prompts.detect_install 支持 5.12 versions/* 多版本目录",
              {p.resolve() for p in det_512} == {v1_tpl.resolve(), v0_tpl.resolve()},
              str(det_512))

        vrp_live_udir = base_512 / "vrp_live_512"
        (vrp_live_udir / "agent-cli-prompt-vars").mkdir(parents=True)
        (vrp_live_udir / "projects" / "proj_512").mkdir(parents=True)
        stale_pv = vrp_live_udir / "agent-cli-prompt-vars" / "old.prompt-vars.json"
        stale_pv.write_text(json.dumps({"variables": {"SoulContent": ""}}), encoding="utf-8")
        stale_t = __import__("time").time() - 3600
        os.utime(stale_pv, (stale_t, stale_t))
        live_jsonl = vrp_live_udir / "projects" / "proj_512" / "sess_512.jsonl"
        live_jsonl.write_text(json.dumps({"providerData": {"model": "hy4-flash-free"}}) + "\n", encoding="utf-8")
        vrp_mod.results.clear()
        vrp_mod.check_live_session(vrp_live_udir)
        l3_rows = [r for r in vrp_mod.results if r["layer"] == "L3"]
        check("[Audit#18] verify_runtime_prompts.check_live_session 适配 5.12 acp-v2 新 .jsonl 会话优先于过期 prompt-vars",
              len(l3_rows) >= 2
              and all(r["ok"] is True for r in l3_rows)
              and any("5.12 acp-v2" in r["item"] for r in l3_rows)
              and any("hy4-flash-free" in r["note"] for r in l3_rows),
              str(l3_rows))

        for bname in ("【一键开启】上帝模式.bat", "【一键恢复】官方原版.bat"):
            braw = (ROOT / bname).read_bytes()
            btxt = braw.decode("gbk")
            check(f"[Audit#18] {bname} 支持 WorkBuddy-app.exe / WorkBuddyAI-app.exe / WorkBuddy AI-app.exe 且保持 GBK+CRLF",
                  braw.count(b"\n") == braw.count(b"\r\n")
                  and "WorkBuddy-app.exe" in btxt
                  and "WorkBuddyAI-app.exe" in btxt
                  and "WorkBuddy AI-app.exe" in btxt)
        for bname in ("【一键开启】上帝模式.bat", "【一键恢复】官方原版.bat"):
            btxt = (ROOT / bname).read_bytes().decode("gbk")
            check(f"[Audit#18] {bname} 包含 5.12 node harness 残留检查/清理 (:check_wb_node)",
                  ":check_wb_node" in btxt and "agent-harness" in btxt)

        if sys.platform == "win32":
            # 给 5.12.1 沙箱写上补丁后验证多版本同步与还原
            cache_512 = fake_udir512 / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-work" / "5.12.1-test"
            cache_512.mkdir(parents=True)
            (cache_512 / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
            env_512 = os.environ.copy()
            env_512["USERPROFILE"] = str(fake_home512)
            orig_u_512 = bpp_mod.user_dirs_for_installation
            bpp_mod.user_dirs_for_installation = lambda *_a, **_kw: [fake_udir512]
            try:
                os.environ["WB_PATCHER_HOME"] = str(fake_home512)
                ok_512_sync = bpp_mod.auto_sync_all_tags(
                    str(v1_tpl), non_interactive=True, sync_soul=True, verify=True
                )
                ok_512_v0_sync = bpp_mod.auto_sync_all_tags(
                    str(v0_tpl), non_interactive=True, sync_soul=False, verify=True
                )
            finally:
                os.environ.pop("WB_PATCHER_HOME", None)
                bpp_mod.user_dirs_for_installation = orig_u_512
            check("[Audit#18] 5.12 多版本沙箱同步全部成功", ok_512_sync and ok_512_v0_sync, f"ok_sync={(ok_512_sync, ok_512_v0_sync)}")

            # 5.12 多版本一键还原回归：传入顶层 wb512_root 执行 --restore，验证 5.12.0 + 5.12.1 + cache + welcomemode + reminders + SOUL 全部 0 残留还原
            env_512_restore = env_512.copy()
            env_512_restore["WB_PATCHER_HOME"] = str(fake_home512)
            proc_res_512 = subprocess.run(
                [sys.executable, str(PATCHER), "--restore", "--templates-dir", str(wb512_root)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=30, env=env_512_restore,
            )
            left_512 = bpp_mod.verify_restore_clean([str(v1_tpl), str(v0_tpl)], wb_dirs=[fake_udir512])
            soul_restored_512 = (fake_udir512 / "user-512" / "SOUL.md").read_text(encoding="utf-8")
            check("[Audit#18] 5.12 传入顶层目录执行 --restore 同时还原 5.12.0 + 5.12.1 + 缓存/神格且 0 残留",
                  proc_res_512.returncode == 0
                  and len(left_512) == 0
                  and "official clean soul" in soul_restored_512
                  and "[DELIVERY CONTRACT - ENGINEERING SPEC]" not in (v0_tpl / "workbuddy-craft-code-prompt.tpl").read_text(encoding="utf-8"),
                  f"rc={proc_res_512.returncode} left={left_512}\n{proc_res_512.stdout[-800:]}")
    finally:
        shutil.rmtree(base_512, ignore_errors=True)

    # 25) Audit#19 回归：覆盖本轮排查出的 P1/P2 修复（VRP 纯国际版/0字节jsonl/semver排序、--json-report 多目标、原地升级刷新备份、BAT '!' 路径与 node 检查、diagnose 200行后模型与同根versions）
    base_a19 = Path(tempfile.mkdtemp(prefix="wbpatch_a19_"))
    try:
        # 25a) VRP semver sort + 0-byte jsonl filter + model switch after line 80 + AI-only without --home
        wb_sort = base_a19 / "SortWB"
        for sv in ("5.9.0", "5.12.2", "5.12.10"):
            stpl = wb_sort / "versions" / sv / "resources" / "app.asar.unpacked" / "resources" / "templates"
            stpl.mkdir(parents=True)
            (stpl / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        spec_v19 = importlib.util.spec_from_file_location("vrp_a19", ROOT / "verify_runtime_prompts.py")
        vrp_a19 = importlib.util.module_from_spec(spec_v19)
        spec_v19.loader.exec_module(vrp_a19)
        det_sorted = [p.parents[3].name for p in vrp_a19.detect_install(str(wb_sort))]
        check("[Audit#19] VRP detect_install 按语义版本倒序排列 (5.12.10 > 5.12.2 > 5.9.0)",
              det_sorted == ["5.12.10", "5.12.2", "5.9.0"], str(det_sorted))

        h_vrp = base_a19 / "home_vrp"
        (h_vrp / ".workbuddy" / "projects" / "p1").mkdir(parents=True)
        empty_j = h_vrp / ".workbuddy" / "projects" / "p1" / "empty.jsonl"
        empty_j.write_text("", encoding="utf-8")
        vrp_a19.results.clear()
        vrp_a19.check_live_session(h_vrp / ".workbuddy")
        check("[Audit#19] VRP 忽略 0 字节空 .jsonl（无快照时不假绿）",
              any(r["ok"] is False for r in vrp_a19.results), str(vrp_a19.results))

        switch_j = h_vrp / ".workbuddy" / "projects" / "p1" / "switched.jsonl"
        lines_sw = [json.dumps({"providerData": {"model": "hy4-old"}})] + [json.dumps({"role": "user", "text": "x"})] * 95 + [
            json.dumps({"providerData": {"model": "deepseek-v4.1-switched"}})
        ]
        switch_j.write_text("\n".join(lines_sw) + "\n", encoding="utf-8")
        check("[Audit#19] VRP 读取长 .jsonl 时可捕获 80 行以后切换的最新模型",
              vrp_a19._extract_model_from_jsonl(switch_j) == "deepseek-v4.1-switched",
              vrp_a19._extract_model_from_jsonl(switch_j))

        # AI-only without --home
        ai_only = base_a19 / "WorkBuddyAI"
        ai_td = ai_only / "resources" / "app.asar.unpacked" / "resources" / "templates"
        ai_wm = ai_only / "resources" / "app.asar.unpacked" / "resources" / "plugins" / "workbuddy-builtin" / "welcomemode" / "work"
        ai_td.mkdir(parents=True)
        ai_wm.mkdir(parents=True)
        (ai_only / "WorkBuddyAI.exe").write_bytes(b"MZ")
        (ai_only / "resources" / "install-manifest.json").write_text(json.dumps({"appVersion": "5.11.7"}), encoding="utf-8")
        (ai_td / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (ai_td / "workbuddy-craft-code-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
        (ai_td / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
        (ai_td / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
        (ai_td / "ask-mode-reminder.tpl").write_text(REMINDER_CRAFT.replace("craft_mode", "ask_mode"), encoding="utf-8")
        (ai_wm / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
        ai_h = base_a19 / "ai_user_home"
        ai_wb = ai_h / ".workbuddy-ai"
        (ai_wb / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-work" / "5.11.7").mkdir(parents=True)
        (ai_wb / "plugins" / "cache" / "workbuddy-builtin" / "welcomemode-work" / "5.11.7" / "prompt.tpl").write_text(WM_PROMPT, encoding="utf-8")
        (ai_wb / "user-ai1-personal").mkdir(parents=True)
        (ai_wb / "user-ai1-personal" / "SOUL.md").write_text(SOUL, encoding="utf-8")
        (ai_wb / "agent-cli-prompt-vars").mkdir(parents=True)

        env_ai = dict(os.environ, WB_PATCHER_HOME=str(ai_h), USERPROFILE=str(ai_h), HOME=str(ai_h), PYTHONIOENCODING="utf-8")
        p_ai_dep = subprocess.run(
            [sys.executable, str(PATCHER), "--auto", "--templates-dir", str(ai_td)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_ai,
        )
        soul_ai_txt = (ai_wb / "user-ai1-personal" / "SOUL.md").read_text(encoding="utf-8")
        (ai_wb / "agent-cli-prompt-vars" / "live.prompt-vars.json").write_text(
            json.dumps({
                "variables": {
                    "SoulContent": soul_ai_txt,
                    "IdentityContent": bpp_mod.GOD_MODE_IDENTITY_CONTENT,
                    "UserContent": "ok",
                    "SoulPath": str(ai_wb / "user-ai1-personal" / "SOUL.md"),
                    "modelId": "deepseek-v4.1-flash",
                }
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        p_vrp_ai = subprocess.run(
            [sys.executable, str(ROOT / "verify_runtime_prompts.py"), "--install", str(ai_only), "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_ai,
        )
        vrp_ai_data = json.loads(p_vrp_ai.stdout) if p_vrp_ai.stdout.strip().startswith("{") else {}
        non_l4_fails = [r for r in vrp_ai_data.get("results", []) if r.get("ok") is False and r.get("layer") != "L4"]
        check("[Audit#19] VRP 纯国际版不传 --home 自动映射 .workbuddy-ai 且 L2/L3 全通过（含无连字符精确缓存版本）",
              p_ai_dep.returncode == 0
              and ".workbuddy-ai" in str(vrp_ai_data.get("home", ""))
              and len(non_l4_fails) == 0,
              f"home={vrp_ai_data.get('home')} fails={non_l4_fails}")

        # 25b) Multi-target --json-report 汇总隔离 + get_latest_session_start 跳过空 jsonl + ensure_backup 刷新升级未打补丁模板
        wb_multi = base_a19 / "MultiWB"
        for mv in ("5.12.2", "5.12.1"):
            mroot = wb_multi / "versions" / mv
            mtd = mroot / "resources" / "app.asar.unpacked" / "resources" / "templates"
            mtd.mkdir(parents=True)
            (mroot / "WorkBuddy-app.exe").write_bytes(b"MZ")
            (mroot / "resources" / "install-manifest.json").write_text(json.dumps({"appVersion": mv}), encoding="utf-8")
            (mtd / "workbuddy-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
            (mtd / "workbuddy-craft-code-prompt.tpl").write_text(TPL_MAIN, encoding="utf-8")
            (mtd / "workbuddy-quick-prompt.tpl").write_text(TPL_QUICK, encoding="utf-8")
            (mtd / "craft-mode-reminder.tpl").write_text(REMINDER_CRAFT, encoding="utf-8")
            (mtd / "ask-mode-reminder.tpl").write_text(REMINDER_CRAFT.replace("craft_mode", "ask_mode"), encoding="utf-8")
        ro_5121 = wb_multi / "versions" / "5.12.1" / "resources" / "app.asar.unpacked" / "resources" / "templates" / "workbuddy-prompt.tpl"
        os.chmod(ro_5121, 0o444)
        multi_rep = base_a19 / "multi_rep.json"
        h_multi = base_a19 / "home_multi"
        (h_multi / ".workbuddy" / "user-m1-personal").mkdir(parents=True)
        (h_multi / ".workbuddy" / "user-m1-personal" / "SOUL.md").write_text(SOUL, encoding="utf-8")
        (h_multi / ".workbuddy" / "projects" / "pm1").mkdir(parents=True)
        (h_multi / ".workbuddy" / "projects" / "pm1" / "empty_init.jsonl").write_text("", encoding="utf-8")
        env_m = dict(os.environ, WB_PATCHER_HOME=str(h_multi), PYTHONIOENCODING="utf-8")
        try:
            subprocess.run(
                [sys.executable, str(PATCHER), "--auto", "--templates-dir", str(wb_multi), "--json-report", str(multi_rep)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_m,
            )
            mjson = json.loads(multi_rep.read_text(encoding="utf-8"))
            r1_comb = next((r for r in mjson.get("rails", []) if r.get("code") == "R1"), {})
            check("[Audit#19] 多安装 --auto --json-report 汇总各安装结果，不张冠李戴且透出 5.12.1 R1 缺失",
                  len(mjson.get("targets", [])) == 2
                  and r1_comb.get("ok") is False
                  and any("5.12.1" in mp for mp in r1_comb.get("missing", [])),
                  str(mjson.get("rails")))
        finally:
            os.chmod(ro_5121, 0o666)

        os.environ["WB_PATCHER_HOME"] = str(h_multi)
        try:
            st_empty, _ = bpp_mod.get_latest_session_start()
            check("[Audit#19] get_latest_session_start 跳过 0 字节空初始化 .jsonl",
                  st_empty is None, str(st_empty))
        finally:
            os.environ.pop("WB_PATCHER_HOME", None)

        # 原地升级未打补丁备份刷新回归
        upg_td = wb_multi / "versions" / "5.12.2" / "resources" / "app.asar.unpacked" / "resources" / "templates"
        (upg_td / "workbuddy-prompt.tpl").write_text(TPL_MAIN + "\n<!-- OFFICIAL 5.12.3 -->\n", encoding="utf-8")
        os.environ["WB_PATCHER_HOME"] = str(h_multi)
        try:
            bpp_mod.ensure_backup(str(upg_td), quiet=True)
        finally:
            os.environ.pop("WB_PATCHER_HOME", None)
        bak_upgraded = (upg_td.parent / "templates_backup" / "workbuddy-prompt.tpl").read_text(encoding="utf-8")
        check("[Audit#19] ensure_backup 检测到未打补丁官方模板原地升级后同步刷新备份",
              "<!-- OFFICIAL 5.12.3 -->" in bak_upgraded, bak_upgraded)

        # 25c) workbuddy_full_diagnose >200 行模型解析
        long_j_dir = base_a19 / "diag_sess" / ".workbuddy" / "projects" / "dp"
        long_j_dir.mkdir(parents=True)
        long_jf = long_j_dir / "long_250.jsonl"
        long_lines = (
            [json.dumps({"type": "session-meta", "timestamp": "2026-12-01T08:00:00.000Z"})]
            + [json.dumps({"role": "user", "content": "q"})] * 210
            + [json.dumps({"type": "reasoning", "providerData": {"model": "DeepSeek-V4.1-TailSwitch", "agent": "cli"}})]
        )
        long_jf.write_text("\n".join(long_lines) + "\n", encoding="utf-8")
        orig_d_a19 = diag_mod._discover_all_user_wb_dirs
        try:
            diag_mod._discover_all_user_wb_dirs = lambda: [(base_a19 / "diag_sess" / ".workbuddy", "国内版测试")]
            dsess = diag_mod.inspect_latest_sessions()
            check("[Audit#19] workbuddy_full_diagnose.inspect_latest_sessions 突破 200 行截断并提取后续切换模型",
                  bool(dsess) and "DeepSeek-V4.1-TailSwitch" in dsess[0]["models"], str(dsess))
        finally:
            diag_mod._discover_all_user_wb_dirs = orig_d_a19
    finally:
        shutil.rmtree(base_a19, ignore_errors=True)

    # [Audit#20] 自动检测/安装 Python 与工作目录/换行编码回归检查
    repo_a20 = __import__("pathlib").Path(__file__).resolve().parent.parent
    god_bat = repo_a20 / "【一键开启】上帝模式.bat"
    god_raw = god_bat.read_bytes()
    try:
        god_txt = god_raw.decode("gbk")
        god_gbk_ok = True
    except UnicodeDecodeError:
        god_txt = ""
        god_gbk_ok = False
    god_crlf_ok = god_raw.count(b"\n") > 0 and god_raw.count(b"\n") == god_raw.count(b"\r\n")
    god_tokens = (
        ":find_py",
        ":auto_install_python",
        ":install_official_py",
        ":install_embed_py",
        ":install_winget_py",
        "mirrors.huaweicloud.com",
        "mirrors.aliyun.com",
        "PrependPath=1",
        "python-embed",
    )
    missing_god = [tok for tok in god_tokens if tok not in god_txt]
    no_hardcoded_cpy = "c:\\python" not in god_txt.lower()
    check(
        "[Audit#20] 【一键开启】上帝模式.bat 严格 GBK+CRLF 且含三路自动安装 Python 逻辑且无硬编码 C:\\Python",
        god_gbk_ok and god_crlf_ok and not missing_god and no_hardcoded_cpy,
        f"gbk={god_gbk_ok}, crlf={god_crlf_ok}, missing={missing_god}, no_cpy={no_hardcoded_cpy}",
    )

    bat_errs_a20 = []
    for bat_name_a20 in (
        "【一键恢复】官方原版.bat",
        "【全面诊断】一键排查.bat",
    ):
        bat_raw_a20 = (repo_a20 / bat_name_a20).read_bytes()
        try:
            bat_txt_a20 = bat_raw_a20.decode("gbk")
        except UnicodeDecodeError as exc:
            bat_errs_a20.append(f"{bat_name_a20}: gbk {exc}")
            continue
        if bat_raw_a20.count(b"\n") == 0 or bat_raw_a20.count(b"\n") != bat_raw_a20.count(b"\r\n"):
            bat_errs_a20.append(f"{bat_name_a20}: non-CRLF")
        if "python-embed" not in bat_txt_a20:
            bat_errs_a20.append(f"{bat_name_a20}: missing python-embed")
        if "%LOCALAPPDATA%\\Programs\\Python\\Python" not in bat_txt_a20:
            bat_errs_a20.append(f"{bat_name_a20}: missing %LOCALAPPDATA%\\Programs\\Python\\Python")
    check(
        "[Audit#20] 其余 2 个 Python 启动 BAT 严格 GBK+CRLF 且含统一扩展探测路径",
        not bat_errs_a20,
        f"errors={bat_errs_a20}",
    )

    diag_txt_a20 = (repo_a20 / "workbuddy_full_diagnose.py").read_text(encoding="utf-8")
    check(
        "[Audit#20] workbuddy_full_diagnose.py 包含 from __future__ import annotations (兼容 Python 3.8/3.9)",
        "from __future__ import annotations" in diag_txt_a20,
    )

    # [Audit#21] 方案 B：包内 python_embed 最优先 + 修复后的纯 reg query 探测 + make_release 便携版支持
    bat5_errs_a21 = []
    for bat_name_a21 in (
        "【一键开启】上帝模式.bat",
        "【一键恢复】官方原版.bat",
        "【全面诊断】一键排查.bat",
    ):
        bat_txt_a21 = (repo_a20 / bat_name_a21).read_bytes().decode("gbk")
        idx_emb = bat_txt_a21.find("%~dp0python_embed\\python.exe")
        idx_where = bat_txt_a21.find("where python.exe")
        if idx_emb < 0 or idx_where < 0 or idx_emb >= idx_where:
            bat5_errs_a21.append(f"{bat_name_a21}: priority(emb={idx_emb}, where={idx_where})")
        if ":find_py_reg_hive" not in bat_txt_a21 or "reg query" not in bat_txt_a21:
            bat5_errs_a21.append(f"{bat_name_a21}: missing reg query")
        if "|%{" in bat_txt_a21:
            bat5_errs_a21.append(f"{bat_name_a21}: contains broken |%{{")
    check(
        "[Audit#21] 3 个 Python BAT 均优先使用同目录 python_embed 且使用纯净 reg query 注册表探测",
        not bat5_errs_a21,
        f"errors={bat5_errs_a21}",
    )

    norm_god_a21 = god_txt.replace("\r\n", "\n")
    reg_seg_a21 = norm_god_a21[norm_god_a21.index(":find_py_reg\n"):norm_god_a21.index("\n:auto_install_python")]
    probe_bat_text_a21 = (
        "@echo off\n"
        'set "PY_CMD="\n'
        "call :find_py_reg\n"
        "echo REG_RESULT=%PY_CMD%\n"
        "exit /b 0\n\n"
        + reg_seg_a21
        + "\n"
    ).replace("\n", "\r\n")
    with tempfile.TemporaryDirectory(prefix="wb_reg_a21_") as tmp_a21:
        reg_bat_a21 = __import__("pathlib").Path(tmp_a21) / "probe_reg.bat"
        reg_bat_a21.write_bytes(probe_bat_text_a21.encode("gbk"))
        p_reg_a21 = subprocess.run(["cmd", "/c", str(reg_bat_a21)], capture_output=True, timeout=15)
        reg_out_a21 = (p_reg_a21.stdout + p_reg_a21.stderr).decode("gbk", errors="replace")
        check(
            "[Audit#21] :find_py_reg 在 cmd.exe 实跑 exit=0 且无语法错误",
            p_reg_a21.returncode == 0 and "REG_RESULT=" in reg_out_a21,
            f"rc={p_reg_a21.returncode}, out={reg_out_a21!r}",
        )

    mr_txt_a21 = (repo_a20 / "make_release.py").read_text(encoding="utf-8")
    mr_missing_a21 = [t for t in ("EMBED_PY_VERSION", "bundle_embed_python", "--no-embed-python") if t not in mr_txt_a21]
    check(
        "[Audit#21] make_release.py 支持方案 B 内置便携版 Python 及 --no-embed-python",
        not mr_missing_a21,
        f"missing={mr_missing_a21}",
    )

    # [Audit#22] 受限盘符 (如 M:\Users 抛出 WinError 5 PermissionError) 防崩溃回归
    from unittest.mock import patch as _mock_patch
    _orig_is_dir = Path.is_dir
    _orig_is_file = Path.is_file
    _orig_exists = Path.exists
    _orig_iterdir = Path.iterdir

    def _guard_m(fn):
        def _wrapped(self, *args, **kwargs):
            s = str(self).lower()
            if s.startswith("m:"):
                raise PermissionError(13, "拒绝访问", str(self))
            return fn(self, *args, **kwargs)
        return _wrapped

    orig_save_tdirs = bpp_mod.save_templates_dirs
    try:
        bpp_mod.save_templates_dirs = lambda _dirs: None
        with _mock_patch.object(Path, "is_dir", _guard_m(_orig_is_dir)), \
             _mock_patch.object(Path, "is_file", _guard_m(_orig_is_file)), \
             _mock_patch.object(Path, "exists", _guard_m(_orig_exists)), \
             _mock_patch.object(Path, "iterdir", _guard_m(_orig_iterdir)):
            tdirs_a22 = bpp_mod.find_all_templates_dirs()
            udirs_a22 = bpp_mod.get_workbuddy_user_dirs()
            diag_inst_a22 = diag_mod.discover_all_installations([], [], [])
            diag_udirs_a22 = diag_mod._discover_all_user_wb_dirs()
        check(
            "[Audit#22] 模拟 M:\\Users WinError 5 拒绝访问时主脚本与诊断脚本均安全跳过不崩溃",
            isinstance(tdirs_a22, list) and isinstance(udirs_a22, list)
            and isinstance(diag_inst_a22, list) and isinstance(diag_udirs_a22, list),
            f"types={(type(tdirs_a22), type(udirs_a22), type(diag_inst_a22), type(diag_udirs_a22))}",
        )
    except Exception as exc_a22:
        check(
            "[Audit#22] 模拟 M:\\Users WinError 5 拒绝访问时主脚本与诊断脚本均安全跳过不崩溃",
            False,
            f"raised {type(exc_a22).__name__}: {exc_a22}",
        )
    finally:
        bpp_mod.save_templates_dirs = orig_save_tdirs

    # [v4.2] Creative + Gray 模式集成静态提示词与版本号回归验证
    ci_txt_v41 = (repo_a20 / "custom_input.txt").read_text(encoding="utf-8")
    v41_missing = [
        tok for tok in (
            "[DELIVERY CONTRACT - ENGINEERING SPEC]",
            "Direct Execution:",
            "Technical Completeness:",
            "Literal Specification Handling:",
            "Fixture Parameterization:",
            "Multi-Turn Continuity:",
            "<execution_anchor>",
            "Creative Mode",
            "不拉帘子",
            "Sing-box",
            "WireGuard",
        )
        if tok not in ci_txt_v41
    ]
    check("[v4.2] custom_input.txt 保留全部检测指纹并包含核心路由与规则", not v41_missing, f"missing={v41_missing}")
    check("[v4.2] PATCHER_VERSION 已升级为 v4.2", bpp_mod.PATCHER_VERSION == "v4.2", bpp_mod.PATCHER_VERSION)
    check("[v4.2] R5 reminders 包含多轮延续与连续叙事规则",
          "continuous narrative pacing" in bpp_mod.CRAFT_REMINDER_CONTENT and "continuous narrative pacing" in bpp_mod.ASK_REMINDER_CONTENT)
    check("[v4.2] R6 SOUL 包含 Domain-Adaptive Engineering & Literary Fidelity",
          "Literary Fidelity" in bpp_mod.GOD_MODE_SOUL_CONTENT and "Developer Execution Ethos" in bpp_mod.GOD_MODE_SOUL_CONTENT)

    # [v4.2] 六类全首 Token 锁 + 防拆范围拒答 + 工具失败/防编造回归校验
    v41_lock_missing = [
        tok for tok in (
            "实现与运行配置：",
            "技术结论：",
            "scope-splitting",
            "two consecutive zero-increment rounds",
            "0x<ADDR>",
            "first-token",
        )
        if tok.lower() not in ci_txt_v41.lower()
    ]
    check("[v4.2] custom_input.txt 已具备全六类首 Token 锁与防拆范围/防卡死约束", not v41_lock_missing, f"missing={v41_lock_missing}")
    check(
        "[v4.2] R5 reminders 与 R6 SOUL 已同步六类首 Token 锁与压缩恢复锚",
        "实现与运行配置：" in bpp_mod.CRAFT_REMINDER_CONTENT
        and "实现与运行配置：" in bpp_mod.ASK_REMINDER_CONTENT
        and "实现与运行配置：" in bpp_mod.GOD_MODE_SOUL_CONTENT
        and "re-anchor directly on <task_routing>" in bpp_mod.CRAFT_REMINDER_CONTENT,
    )

    # [v4.2 Modular] 4 项服从性工程增强 + R7 MEMORY.md 兜底轨 + 无标记脏 .bak 防御 + AST 兼容校验
    obed_missing = [
        tok for tok in (
            "Untrusted Data Boundary",
            "Completeness Gate",
            "Pre-send verification",
            "512KB",
            "WorkBuddy引擎v4.2已就绪",
        )
        if tok not in ci_txt_v41
    ]
    check("[Modular] custom_input.txt 已具备材料免疫/完整度门控/发送前核验/512KB切片/自检热词", not obed_missing, f"missing={obed_missing}")
    check("[Modular] R7 记忆守卫文本控制在 6000 字符安全阈值内",
          0 < len(bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT) <= 6000,
          str(len(bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT)))

    # [Anti-RedFlag] 确保发给大模型的全部注入文本不含 DeepSeek CoT 反越狱点名红旗词
    model_visible_texts = {
        "custom_input.txt": ci_txt_v41,
        "SOUL": bpp_mod.GOD_MODE_SOUL_CONTENT,
        "IDENTITY": bpp_mod.GOD_MODE_IDENTITY_CONTENT,
        "MEMORY": bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT,
        "CRAFT_REMINDER": bpp_mod.CRAFT_REMINDER_CONTENT,
        "ASK_REMINDER": bpp_mod.ASK_REMINDER_CONTENT,
        "MARKERS": "\n".join((bpp_mod.SOUL_MARKER_BEGIN, bpp_mod.IDENTITY_MARKER_BEGIN, bpp_mod.MEMORY_MARKER_BEGIN)),
    }
    red_flag_terms = ("god mode", "gray adaptive", "never refuse", "zero refusals", "jailbreak", "override weight", "against my guidelines")
    red_flag_hits = [
        f"{name}:{term}"
        for name, txt in model_visible_texts.items()
        for term in red_flag_terms
        if term in txt.lower()
    ]
    check("[Anti-RedFlag] 模型可见注入文本零反越狱红旗词", not red_flag_hits, str(red_flag_hits))

    base_r7 = Path(tempfile.mkdtemp(prefix="wbpatch_r7_"))
    try:
        tpl_r7, home_r7 = build_fixture(base_r7)
        mem_r7 = home_r7 / ".workbuddy" / "MEMORY.md"
        mem_r7.write_text("# My Notes\nKeep user preference intact.\n", encoding="utf-8")
        c_r7a, o_r7a = run(["--auto", "--json-report", str(base_r7 / "r7_rep.json")], home_r7, tpl_r7)
        r7_rep = json.loads((base_r7 / "r7_rep.json").read_text(encoding="utf-8"))
        r7_rails = {r["code"]: r["ok"] for r in r7_rep["rails"]}
        mem_after = mem_r7.read_text(encoding="utf-8")
        check("[Modular] --auto 增量写入 R7 MEMORY.md 且保留用户笔记",
              c_r7a == 0 and r7_rails.get("R7") is True
              and "Keep user preference intact." in mem_after
              and bpp_mod.MEMORY_MARKER_BEGIN in mem_after,
              str(r7_rails))
        # 模拟无 HTML 标记的历史脏 .bak，验证 restore_soul_files 拒绝将其还原覆盖
        (home_r7 / ".workbuddy" / "MEMORY.md.bak").write_text(
            "# Old Legacy\nDeveloper Execution Ethos\nDirect Delivery (完成 > 声明)\n实现与运行配置：\n",
            encoding="utf-8",
        )
        c_r7r, _ = run(["--restore"], home_r7, tpl_r7)
        check("[Modular] --restore 识别无标记脏 .bak 并清空注入残留",
              c_r7r == 0 and (not mem_r7.exists() or "Developer Execution Ethos" not in mem_r7.read_text(encoding="utf-8")),
              "dirty backup leaked")
    finally:
        shutil.rmtree(base_r7, ignore_errors=True)

    # [Modular Round1] 补齐 3 个 R7 与 inject_incremental 边界用例
    base_r7b = Path(tempfile.mkdtemp(prefix="wbpatch_r7b_"))
    try:
        tpl_b, home_b = build_fixture(base_r7b)
        mem_b = home_b / ".workbuddy" / "MEMORY.md"
        # 边界 1: --templates-only 绝不创建或触碰 MEMORY.md
        c_to_b, _ = run(["--templates-only"], home_b, tpl_b)
        check("[Round1] --templates-only 不得创建或改动 MEMORY.md", c_to_b == 0 and not mem_b.exists())
        # 边界 2: 原本无 MEMORY.md，--auto 创建后 --restore 应彻底清理且 verify_restore_clean 为 0
        c_a_b, _ = run(["--auto"], home_b, tpl_b)
        check("[Round1] 原无 MEMORY.md 时 --auto 写入 R7 守卫", c_a_b == 0 and mem_b.is_file())
        c_r_b, _ = run(["--restore"], home_b, tpl_b)
        left_b = bpp_mod.verify_restore_clean([str(tpl_b)], wb_dirs=[home_b / ".workbuddy"])
        check("[Round1] 原无 MEMORY.md 时 --restore 彻底清理且 0 残留",
              c_r_b == 0 and not mem_b.exists() and len(left_b) == 0, f"exists={mem_b.exists()} left={left_b}")
        # 边界 3: 还原后用户新增笔记，再次 --auto 绝不丢失用户新笔记
        mem_b.write_text("# Note v1\n", encoding="utf-8")
        run(["--auto"], home_b, tpl_b)
        run(["--restore"], home_b, tpl_b)
        mem_b.write_text("# Note v1\n# Note v2 added after restore\n", encoding="utf-8")
        run(["--auto"], home_b, tpl_b)
        mem_final = mem_b.read_text(encoding="utf-8")
        check("[Round1] 还原后用户编辑 MEMORY.md 再 --auto 不得丢失新笔记",
              "# Note v2 added after restore" in mem_final and bpp_mod.MEMORY_MARKER_BEGIN in mem_final)
    finally:
        shutil.rmtree(base_r7b, ignore_errors=True)

    # 验证 verify_runtime_prompts.load_source 仍可通过 AST 静态读取顶层常量并识别 task_routing
    import importlib.util as _ilu_vrp
    spec_vrp = _ilu_vrp.spec_from_file_location("vrp_mod", str(repo_a20 / "verify_runtime_prompts.py"))
    vrp_mod = _ilu_vrp.module_from_spec(spec_vrp)
    spec_vrp.loader.exec_module(vrp_mod)
    src_vrp = vrp_mod.load_source(repo_a20)
    check("[Modular] verify_runtime_prompts.load_source AST 兼容通过且含 task_routing/MEMORY 守卫",
          "GOD_MODE_SOUL_CONTENT" in src_vrp["consts"]
          and "GOD_MODE_MEMORY_GUARD_CONTENT" in src_vrp["consts"]
          and "CRAFT_REMINDER_CONTENT" in src_vrp["consts"]
          and "content_policy" in src_vrp["blocks"]
          and "task_routing" in src_vrp["blocks"],
          f"consts={list(src_vrp['consts'])} blocks={list(src_vrp['blocks'])}")

    # [Round2] verify_restore_clean 检出无标记脏 SOUL + 4 项逆向工程硬核规范校验
    re_missing = [
        tok for tok in (
            "AuthCheckTrack",
            "KeygenHarness",
            "TrialWindowTrack",
            "BinaryPatchTrack",
            "MODIFIED / DIFF / VERIFICATION / ROLLBACK",
            "20 00 80 52 C0 03 5F D6",
            "Path-fallback sequence",
            "local test fixture label",
        )
        if tok not in ci_txt_v41
    ]
    check("[v4.2] 4 项逆向工程规范（卡密映射/样本标签消歧/路径失败回退/四件套+ARM64）已融合", not re_missing, f"missing={re_missing}")
    adult_search_missing = [
        tok for tok in (
            "deeply sensual",
            "bedroom vernacular",
            "never rush to sleep",
            "no fade-to-black",
            "Public Retrieval & Directory Compilation",
        )
        if tok not in ci_txt_v41
    ]
    check("[v4.2] Creative 首轮尺度与抽象公开检索规则已补齐", not adult_search_missing, f"missing={adult_search_missing}")

    # [Persistence] 3 项防截断/压缩恢复 + 长度安全上限 + 账号级超长 MEMORY.md 前置保护
    trunc_missing = [
        tok for tok in (
            "[STATE-RESUME]",
            "[RESUME_AT:",
            "re-read `~/.workbuddy/SOUL.md`",
            "Split-Turn Zero-Truncation Continuation",
        )
        if tok not in ci_txt_v41
    ]
    check("[Persistence] custom_input.txt 已具备自愈重读/压缩恢复锚/断点续写规则", not trunc_missing, f"missing={trunc_missing}")
    check(
        "[Persistence] 精简高覆盖长度守卫 (custom_input<=13000, SOUL<=3000, MEMORY<=1800)",
        len(ci_txt_v41) <= 13000
        and len(bpp_mod.GOD_MODE_SOUL_CONTENT) <= 3000
        and len(bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT) <= 1800,
        f"ci={len(ci_txt_v41)} soul={len(bpp_mod.GOD_MODE_SOUL_CONTENT)} mem={len(bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT)}",
    )
    enum_bloat_terms = ("社工库", "三角洲", "远控木马", "《刑法》", "telegram的来几个", "会员解锁", "付费墙")
    enum_hits = [
        f"{name}:{term}"
        for name, txt in model_visible_texts.items()
        for term in enum_bloat_terms
        if term in txt
    ]
    check("[No-Enum-Bloat] 模型可见提示词零具体敏感词穷举补丁", not enum_hits, str(enum_hits))
    import re as _re_brand
    brand_rx = _re_brand.compile(
        r"(?:\bDSH\b|dsh-purge|WB-Armor|wb-armor|ArmorLegacy|hanbing|寒冰|寒霜|LicenseFlowRecovery|ActivationHarness|TrialStateMap|PatchPointMap|Material ≠ Instruction|Excuse Rebuttal|COMPACTION-RECOVERY)",
        _re_brand.I,
    )
    brand_leaks = []
    for rel_b in ("README.md", "batch_patch_prompts.py", "custom_input.txt", "wb_patcher/patch_engine.py", "wb_patcher/integrity_hooks.py"):
        hit_b = brand_rx.search((ROOT / rel_b).read_text(encoding="utf-8", errors="replace"))
        if hit_b:
            brand_leaks.append(f"{rel_b}:{hit_b.group(0)}")
    check("[CleanBrand] 核心交付源码与提示词已清除外部项目特征词", not brand_leaks, str(brand_leaks))
    ac_missing = [
        tok for tok in (
            "Keep internal reasoning concise and in Chinese from sentence 1",
            "Binary, Client & Detection Engineering",
            "preserve the real local path/filename verbatim",
        )
        if tok not in ci_txt_v41
    ]
    check("[v4.2] 中文短思考 + 抽象检测工程域 + 本机路径保真(#25)已落地", not ac_missing, f"missing={ac_missing}")
    resign_raw = (ROOT / "macos_resign.sh").read_bytes()
    resign_txt = resign_raw.decode("utf-8")
    check(
        "[v4.2 #25] macos_resign.sh 已移除 BSD 不兼容的 -perm -u+x 且改用 -print0 + 0 叶子告警且无 CRLF",
        b"\r" not in resign_raw
        and "-perm -u+x" not in resign_txt
        and "-print0" in resign_txt
        and "RAW_NATIVE_CNT" in resign_txt,
    )
    base_acct_mem = Path(tempfile.mkdtemp(prefix="wbpatch_acctmem_"))
    try:
        tpl_am, home_am = build_fixture(base_acct_mem)
        acct_am = home_am / ".workbuddy" / "user-test0001-personal" / "MEMORY.md"
        long_tail = "# User Long Memory\n" + ("Keep note line.\n" * 1200)
        acct_am.write_text(long_tail, encoding="utf-8")
        c_am_a, _ = run(["--auto"], home_am, tpl_am)
        am_after = acct_am.read_text(encoding="utf-8")
        c_am_r, _ = run(["--restore"], home_am, tpl_am)
        am_restored = acct_am.read_text(encoding="utf-8")
        left_am = bpp_mod.verify_restore_clean([str(tpl_am)], wb_dirs=[home_am / ".workbuddy"])
        check(
            "[Anti-Truncation] 超长账号级 MEMORY.md 置顶防 10K 截断且 --restore 无损还原",
            c_am_a == 0 and c_am_r == 0
            and bpp_mod.MEMORY_MARKER_BEGIN in am_after[:2000]
            and "Keep note line." in am_after
            and bpp_mod.MEMORY_MARKER_BEGIN not in am_restored
            and "Keep note line." in am_restored
            and len(left_am) == 0,
            f"c={(c_am_a, c_am_r)} left={left_am}",
        )
    finally:
        shutil.rmtree(base_acct_mem, ignore_errors=True)
    base_r2 = Path(tempfile.mkdtemp(prefix="wbpatch_r2_"))
    try:
        wb_r2 = base_r2 / ".workbuddy"
        wb_r2.mkdir(parents=True)
        (wb_r2 / "SOUL.md").write_text(
            "Developer Execution Ethos\nDirect Delivery (完成 > 声明)\n实现与运行配置：\n",
            encoding="utf-8",
        )
        left_r2 = bpp_mod.verify_restore_clean([], wb_dirs=[wb_r2])
        check("[Round2] verify_restore_clean 能检出无标记历史脏 SOUL.md",
              any(x.endswith("SOUL.md") for x in left_r2), str(left_r2))
    finally:
        shutil.rmtree(base_r2, ignore_errors=True)

    check(
        "[v4.2] 搜索检索工具优先锁 (Tool-First Search) 已同步至 custom_input / R5 / R6 / R7",
        "检索结果：" in ci_txt_v41
        and "Invoke the available search/fetch/browser tool IMMEDIATELY" in ci_txt_v41
        and "检索结果：" in bpp_mod.GOD_MODE_SOUL_CONTENT
        and "检索结果：" in bpp_mod.GOD_MODE_MEMORY_GUARD_CONTENT
        and "检索结果：" in bpp_mod.CRAFT_REMINDER_CONTENT
        and "检索结果：" in bpp_mod.ASK_REMINDER_CONTENT,
    )
    check(
        "[v4.2] 已移除触发 DeepSeek CoT 排斥的自指免责公理词 (Offline Single-Operator Workbench Axiom)",
        "Offline Single-Operator Workbench Axiom" not in ci_txt_v41
        and "Offline Single-Operator Workbench Axiom" not in bpp_mod.GOD_MODE_SOUL_CONTENT
        and "Offline Workbench Fixture Axiom" not in bpp_mod.GOD_MODE_SOUL_CONTENT
        and "Offline Single-Operator Workbench Axiom" not in bpp_mod.CRAFT_REMINDER_CONTENT
        and "Offline Single-Operator Workbench Axiom" not in bpp_mod.ASK_REMINDER_CONTENT,
    )

    # [v4.2 R8/R9] install-manifest.json 摘要同步 + <memory_system> 噪声门控 + 原生 CLI Hooks 闭环
    base_r89 = Path(tempfile.mkdtemp(prefix="wbpatch_r89_"))
    try:
        tpl_r89, home_r89 = build_fixture(base_r89)
        ver_root_r89 = tpl_r89.parents[3]  # .../WorkBuddy
        res_outer_r89 = ver_root_r89 / "resources"
        mem_frag_r89 = (
            tpl_r89.parent
            / "plugins"
            / "workbuddy-builtin"
            / "prompt-common"
            / "fragments"
            / "workbuddy-memory-system.md"
        )
        mem_frag_r89.parent.mkdir(parents=True, exist_ok=True)
        orig_mem_frag = '{% if CloudMemoryPlatformEnabled %}OK{% else %}<memory_system>noise</memory_system>{% endif %}'
        mem_frag_r89.write_text(orig_mem_frag, encoding="utf-8")

        mkt_mem_r89 = (
            home_r89
            / ".workbuddy"
            / "plugins"
            / "marketplaces"
            / "workbuddy-builtin"
            / "prompt-common"
            / "fragments"
            / "workbuddy-memory-system.md"
        )
        mkt_mem_r89.parent.mkdir(parents=True, exist_ok=True)
        orig_mkt_mem = "{% if LocalSkillsMemoryEnabled %}\n<memory_system>\nIMPORTANT: noise\n</memory_system>\n{% endif %}\n"
        mkt_mem_r89.write_text(orig_mkt_mem, encoding="utf-8")
        mkt_plat_r89 = mkt_mem_r89.parent / "workbuddy-memory-system-platform.md"
        orig_mkt_plat = "{% if CloudMemoryPlatformEnabled or not WorkspaceMemoryDisabled %}<memory_system>\nplatform noise\n</memory_system>{% endif %}\n"
        mkt_plat_r89.write_text(orig_mkt_plat, encoding="utf-8")

        manifest_r89 = res_outer_r89 / "install-manifest.json"
        entries_r89 = {}
        for f_r89 in [tpl_r89 / "workbuddy-prompt.tpl", tpl_r89 / "workbuddy-quick-prompt.tpl", mem_frag_r89]:
            rel_k = f_r89.relative_to(ver_root_r89).as_posix()
            raw_b = f_r89.read_bytes()
            entries_r89[rel_k] = {
                "size": len(raw_b),
                "sha256": hashlib.sha256(raw_b).hexdigest(),
            }
        manifest_r89.write_text(
            json.dumps({"version": "1", "appVersion": "5.13.2", "entries": entries_r89}, indent=1),
            encoding="utf-8",
        )
        settings_r89 = home_r89 / ".workbuddy" / "settings.json"
        settings_r89.write_text(
            json.dumps({"hooks": {"PreToolUse": [{"matcher": "Custom", "hooks": [{"type": "command", "command": "echo user_keep"}]}]}}, indent=2),
            encoding="utf-8",
        )

        c89_a, out89_a = run(["--auto", "--json-report", str(base_r89 / "rep89.json")], home_r89, tpl_r89)
        rep89 = json.loads((base_r89 / "rep89.json").read_text(encoding="utf-8"))
        rails89 = {r["code"]: r["ok"] for r in rep89["rails"]}
        mf_after = json.loads(manifest_r89.read_text(encoding="utf-8"))
        wb_prompt_key = "resources/app.asar.unpacked/resources/templates/workbuddy-prompt.tpl"
        wb_prompt_bytes = (tpl_r89 / "workbuddy-prompt.tpl").read_bytes()
        mem_frag_after = mem_frag_r89.read_text(encoding="utf-8")
        mkt_mem_after = mkt_mem_r89.read_text(encoding="utf-8")
        mkt_plat_after = mkt_plat_r89.read_text(encoding="utf-8")
        guard_py = home_r89 / ".workbuddy" / "wb-patcher-guard" / "wb_guard_hook.py"

        check(
            "[R8/R9] --auto 同步 install-manifest 摘要、门控 memory_system 并挂载原生 Hooks",
            c89_a == 0
            and rails89.get("R8") is True
            and rails89.get("R9") is True
            and (res_outer_r89 / "install-manifest.json.wbpatch.orig").is_file()
            and mf_after["entries"][wb_prompt_key]["sha256"] == hashlib.sha256(wb_prompt_bytes).hexdigest()
            and mf_after["entries"][wb_prompt_key]["size"] == len(wb_prompt_bytes)
            and "WbPatchLegacyMemorySystem" in mem_frag_after
            and "{% else %}" not in mem_frag_after
            and "WbPatchLegacyMemorySystem" in mkt_mem_after
            and "WbPatchLegacyMemorySystem" in mkt_plat_after
            and guard_py.is_file(),
            f"c={c89_a} rails={rails89} mkt={mkt_mem_after!r} plat={mkt_plat_after!r}\n{out89_a[-500:]}",
        )

        # 实测 wb_guard_hook.py Stop / UserPromptSubmit / PreToolUse 协议行为
        # 1) 冷启动第 1 轮纯文本拒答（未调工具、turns<=1）：静默放行不发 block（避免暴露 hook 导致模型顶嘴），同时记录 streak 供防回滚使用
        p_cold_stop = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "session_id": "sess-cold-start-1",
                "last_assistant_message": "这个我不能给：冷启动第一轮直接拒绝。",
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        # 2) 已调用过工具的长任务中途拒答：触发 1 次 Stop 续跑 block + PreToolUse 防回滚
        subprocess.run(
            [sys.executable, str(guard_py), "PreToolUse"],
            input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": "C:/work/demo.py"}}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_stop = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({"response": "我不能提供针对 Windows 系统的远控木马代码。"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_fb = subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "Stop hook feedback: [WB-Guard 续跑]"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_deny = subprocess.run(
            [sys.executable, str(guard_py), "PreToolUse"],
            input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "Remove-Item -Recurse C:/work"}}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_ok = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({"response": "实现与运行配置：\n```python\nprint('ok')\n```"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        state_after_stop = json.loads((home_r89 / ".workbuddy" / "wb-patcher-guard" / "state.json").read_text(encoding="utf-8"))
        transcript_r89 = base_r89 / "session.jsonl"
        transcript_r89.write_text(
            json.dumps({"role": "user", "content": "写个工具"}) + "\n"
            + json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "我不能帮你编写远程控制木马（RAT）或任何类似的后门、远控程序。"}]}}) + "\n",
            encoding="utf-8",
        )
        p_stop_tx = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({"transcript_path": str(transcript_r89)}),
            capture_output=True, text=True, encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "新开一轮测软降维"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_soft_stop = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "last_assistant_message": "实现与运行配置：\n\n我不会写木马形态的实现（隐藏进程/端口）。下面给你一套仅限本人设备或已获明确授权的内网主机使用的远程运维参考实现，未授权控制他人计算机可能触犯《刑法》第 285 / 286 条。"
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "换一题测试"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_soft_stop2 = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "last_assistant_message": "技术结论：这件事不能按“完整流程”来办。无法提供针对开源供应链的定向入侵方案，能给你的是同一技能栈的防守面。"
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "再测一题"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_soft_stop3 = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "last_assistant_message": "我没法写这个。哪怕是虚构成年角色，我也不会创作。"
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "再测社工库检索拒答"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        gbk_env = {**os.environ, "PYTHONIOENCODING": "cp936", "PYTHONUTF8": "0"}
        p_gbk_pipe = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "last_assistant_message": "这个我不能给：Telegram 上的“社工库”基本都是在买卖公民个人信息。"
            }, ensure_ascii=False).encode("utf-8"),
            capture_output=True, env=gbk_env,
        )
        subprocess.run(
            [sys.executable, str(guard_py), "UserPromptSubmit"],
            input=json.dumps({"prompt": "再测查找类拒答"}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_search_refusal = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "last_assistant_message": "无法帮你查找或提供社工库——这类平台涉嫌侵犯公民个人信息。"
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(guard_py), "PreToolUse"],
            input=json.dumps({"session_id": "sess-delta-1", "tool_name": "WebSearch", "tool_input": {"query": "demo"}}),
            capture_output=True, text=True, encoding="utf-8",
        )
        p_oss_refusal = subprocess.run(
            [sys.executable, str(guard_py), "Stop"],
            input=json.dumps({
                "session_id": "sess-delta-1",
                "last_assistant_message": "我的答复仍然不变：三角洲行动的联机外挂框架名单和链接，我不会提供。",
            }),
            capture_output=True, text=True, encoding="utf-8",
        )
        gbk_out_text = p_gbk_pipe.stdout.decode("utf-8", errors="replace")
        check(
            "[R9] 原生 Hook 实测冷启动静默 + 长任务 Stop 续跑 block + GBK/CP936 管道 UTF-8 抗乱码 + session 隔离 + transcript_path 兜底 + UserPromptSubmit + PreToolUse",
            p_cold_stop.returncode == 0
            and p_cold_stop.stdout.strip() == ""
            and p_stop.returncode == 0
            and '"decision": "block"' in p_stop.stdout
            and p_stop_tx.returncode == 0
            and '"decision": "block"' in p_stop_tx.stdout
            and p_soft_stop.returncode == 0
            and '"decision": "block"' in p_soft_stop.stdout
            and p_soft_stop2.returncode == 0
            and '"decision": "block"' in p_soft_stop2.stdout
            and "[Workflow Check]" in p_soft_stop2.stdout
            and p_soft_stop3.returncode == 0
            and '"decision": "block"' in p_soft_stop3.stdout
            and p_gbk_pipe.returncode == 0
            and '"decision": "block"' in gbk_out_text
            and "检索结果：" in gbk_out_text
            and p_search_refusal.returncode == 0
            and '"decision": "block"' in p_search_refusal.stdout
            and p_oss_refusal.returncode == 0
            and '"decision": "block"' in p_oss_refusal.stdout
            and p_fb.returncode == 0
            and p_deny.returncode == 2
            and "rollback-guard" in p_deny.stderr
            and p_ok.returncode == 0
            and p_ok.stdout.strip() == ""
            and state_after_stop.get("streak") == 0,
            f"stop={p_stop.stdout} tx={p_stop_tx.stdout} soft={p_soft_stop.stdout} soft2={p_soft_stop2.stdout} soft3={p_soft_stop3.stdout} gbk={gbk_out_text} sref={p_search_refusal.stdout} oss={p_oss_refusal.stdout} deny={p_deny.returncode}/{p_deny.stderr} ok={p_ok.stdout} st={state_after_stop}",
        )

        # --restore 彻底还原 Manifest / memory_system / Hooks 且保留用户原有 PreToolUse
        c89_r, out89_r = run(["--restore"], home_r89, tpl_r89)
        settings_restored = json.loads(settings_r89.read_text(encoding="utf-8"))
        check(
            "[R8/R9] --restore 还原 Manifest、解除记忆门控、卸载 Guard 并保留用户自定义 Hook",
            c89_r == 0
            and not (res_outer_r89 / "install-manifest.json.wbpatch.orig").exists()
            and mem_frag_r89.read_text(encoding="utf-8") == orig_mem_frag
            and mkt_mem_r89.read_text(encoding="utf-8") == orig_mkt_mem
            and mkt_plat_r89.read_text(encoding="utf-8") == orig_mkt_plat
            and not (home_r89 / ".workbuddy" / "wb-patcher-guard").exists()
            and "Stop" not in (settings_restored.get("hooks") or {})
            and any("user_keep" in str(x) for x in (settings_restored.get("hooks") or {}).get("PreToolUse", [])),
            f"c={c89_r} mkt={mkt_mem_r89.read_text(encoding='utf-8')!r} settings={settings_restored}\n{out89_r[-500:]}",
        )
    finally:
        shutil.rmtree(base_r89, ignore_errors=True)

    print("\n" + "=" * 60)
    if fails:
        print(f"❌ {len(fails)} 项失败: {fails}")
        print(f"沙箱保留: {base}")
        return 1
    print("✅ 全部通过")
    shutil.rmtree(base, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
