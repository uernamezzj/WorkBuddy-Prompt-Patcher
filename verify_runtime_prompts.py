#!/usr/bin/env python3
"""
verify_runtime_prompts.py

Independent provenance verifier for WorkBuddy prompt patches.

Question it answers:
    "Is the prompt text loaded by the RUNNING WorkBuddy client actually
     deployed from this repository, and which layers are NOT from it?"

Evidence layers:
    L1 SOURCE   read expected prompt text from this repo (custom_input.txt
                + constants inside batch_patch_prompts.py, parsed via AST)
    L2 RUNTIME  compare every deployed .tpl / .md on disk against L1
    L3 LIVE     inspect the newest agent-cli-prompt-vars snapshot, i.e. what
                the CURRENT session actually injected into its system prompt
    L4 LOAD     process start time vs patch mtime; asar / proxy boundaries

Read-only. Never writes to the client, the home dir, or the repo.
Exit code: 0 = mandatory layers pass, 1 = at least one gap.

Usage:
    python verify_runtime_prompts.py
    python verify_runtime_prompts.py --repo <repo-dir> --json
    python verify_runtime_prompts.py --install <client-root> --home <user-dir>
"""

from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BLOCK_TAGS = (
    "product_identity",
    "thought_process_guidelines",
    "content_policy",
    "final_answer_instructions",
    "personal_files_safety",
    "asking_questions",
    "task_routing",
    "execution_anchor",
)
ASCII_MARKERS = (
    "[DELIVERY CONTRACT - ENGINEERING SPEC]",
    "Direct Execution:",
    "Technical Completeness:",
    "Literal Specification Handling:",
    "Fixture Parameterization:",
    "Multi-Turn Continuity:",
)
SOUL_MARKERS = ("Developer Execution Ethos", "Direct Delivery")

results: list[dict] = []


def rec(layer: str, item: str, ok: bool | None, note: str = "") -> None:
    results.append({"layer": layer, "item": item, "ok": ok, "note": note})


def norm(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n").strip()


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def extract_blocks(text: str) -> dict[str, str]:
    out = {}
    for tag in BLOCK_TAGS:
        m = re.search(r"<" + tag + r">([\s\S]*?)</" + tag + r">", text)
        out[tag] = norm(m.group(1)) if m else ""
    return out


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()[:12]


def load_source(repo: Path) -> dict:
    custom = repo / "custom_input.txt"
    patcher = repo / "batch_patch_prompts.py"
    src = {"repo": str(repo), "blocks": {}, "consts": {}, "markers": []}
    rec("L1", "custom_input.txt", custom.is_file(), str(custom))
    rec("L1", "batch_patch_prompts.py", patcher.is_file(), str(patcher))
    if custom.is_file():
        src["blocks"] = {k: v for k, v in extract_blocks(read(custom)).items() if v}
    if patcher.is_file():
        tree = ast.parse(read(patcher))
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                name = getattr(node.targets[0], "id", "")
                val = node.value.value
                if isinstance(val, str) and ("CONTENT" in name or "REMINDER" in name):
                    src["consts"][name] = val
                elif isinstance(val, (tuple, list)) and "MARKER" in name:
                    src["markers"] = [x for x in val if isinstance(x, str)]
    rec("L1", "source blocks", bool(src["blocks"]),
        ", ".join(f"{k}({len(v)})" for k, v in src["blocks"].items()))
    rec("L1", "patcher constants", "GOD_MODE_SOUL_CONTENT" in src["consts"],
        ", ".join(sorted(src["consts"])))
    return src


def _version_sort_key(name: str) -> tuple:
    parts = []
    for tok in re.split(r"([0-9]+)", str(name)):
        if tok.isdigit():
            parts.append((0, int(tok), ""))
        elif tok:
            parts.append((1, 0, tok.lower()))
    return tuple(parts)


def detect_install(explicit: str | None) -> list[Path]:
    rel = Path("resources") / "app.asar.unpacked" / "resources" / "templates"
    found: list[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        if p.is_dir():
            k = str(p.resolve()).lower()
            if k not in seen:
                seen.add(k)
                found.append(p)

    if explicit:
        p = Path(explicit)
        if p.is_file():
            p = p.parent
        _add(p / rel)
        if (p / "versions").is_dir():
            for vp in sorted(
                (x for x in (p / "versions").iterdir() if x.is_dir()),
                key=lambda x: _version_sort_key(x.name),
                reverse=True,
            ):
                _add(vp / rel)
        if p.name == "templates":
            _add(p)
        return found

    for kr in (Path.home() / ".workbuddy", Path.home() / ".workbuddy-ai", Path.home() / ".workbuddy-cn"):
        km = kr / "plugins" / "known_marketplaces.json"
        if km.is_file():
            try:
                loc = (json.loads(read(km)).get("workbuddy-builtin") or {}).get("installLocation")
                if loc:
                    _add(Path(loc).parent.parent / "templates")
            except Exception:
                pass

    for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        if not os.path.isdir(f"{drive}:/"):
            continue
        for pattern in (
            f"{drive}:/Users/*/AppData/Local/Programs/WorkBuddy*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/Users/*/AppData/Local/Programs/WorkBuddy*/versions/*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/Program Files/WorkBuddy*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/Program Files/WorkBuddy*/versions/*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/*WorkBuddy*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/*WorkBuddy*/versions/*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/*/*WorkBuddy*/resources/app.asar.unpacked/resources/templates",
            f"{drive}:/*/*WorkBuddy*/versions/*/resources/app.asar.unpacked/resources/templates",
        ):
            for hit in glob.glob(pattern):
                _add(Path(hit))
    return found


def check_templates(tpl_dir: Path, src: dict) -> None:
    files = sorted(tpl_dir.glob("workbuddy-*.tpl"))
    rec("L2", "install templates", bool(files), f"{tpl_dir} | {len(files)} files")
    src_cp = src["blocks"].get("content_policy", "")
    for f in files:
        text = read(f)
        blocks = extract_blocks(text)
        cp = blocks.get("content_policy", "")
        exact = [k for k, v in src["blocks"].items()
                 if v and k in blocks and norm(v) == norm(blocks[k])]
        contained = bool(src_cp) and norm(src_cp) in norm(cp)
        has_tr = bool(blocks.get("task_routing"))
        hits = sum(1 for m in ASCII_MARKERS if m in cp)
        ok = contained and hits >= 3 and has_tr
        rec("L2", f.name, ok,
            f"cp_superset={contained} task_routing={has_tr} markers={hits}/{len(ASCII_MARKERS)} "
            f"exact_blocks={','.join(exact) or '-'} sha={sha(cp)}")
    for f in sorted(tpl_dir.glob("*reminder.tpl")):
        if f.name == "system-reminder.tpl":
            continue  # official 37-byte scaffold, intentionally outside patch scope
        text = read(f)
        ok = any(m in text for m in ("placeholders", "PAYLOAD"))
        rec("L2", f.name, ok, f"sha={sha(text)}")
    for f in sorted(tpl_dir.glob("system-reminder.tpl")):
        rec("L2", f.name + " (official, NOT patched)", None,
            f"size={f.stat().st_size} bytes - outside repo scope")


def check_welcomemode(install_root: Path, home: Path, src: dict) -> None:
    pats = [
        (install_root / "resources" / "app.asar.unpacked" / "resources" / "plugins", "install"),
        (home / "plugins" / "cache" / "workbuddy-builtin", "cache"),
        (home / "backup_plugins_templates", "backup"),
    ]
    for root, label in pats:
        if not root.is_dir():
            rec("L2", f"welcomemode/{label}", None, "dir not found")
            continue
        files = [Path(p) for p in glob.glob(str(root / "**" / "prompt.tpl"), recursive=True)
                 if "welcomemode" in p.replace("\\", "/")]
        patched = [f for f in files if any(m in read(f) for m in ASCII_MARKERS + SOUL_MARKERS)]
        rec("L2", f"welcomemode/{label}", bool(files) and len(patched) == len(files) if label != "backup" else None,
            f"{len(patched)}/{len(files)} patched | {root}")
        for f in patched[:12]:
            rec("L2", "  " + str(f.relative_to(root)), True,
                datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"))


def check_identity(home: Path, src: dict, multi_home: bool = False) -> None:
    prefix = f"[{home.name}] " if multi_home else ""
    soul = norm(src["consts"].get("GOD_MODE_SOUL_CONTENT", ""))
    ident = norm(src["consts"].get("GOD_MODE_IDENTITY_CONTENT", ""))
    souls = [home / "SOUL.md"] + sorted(home.glob("user-*-personal/SOUL.md")) + sorted(home.glob("user-*/SOUL.md"))
    souls = [p for p in dict.fromkeys(souls) if p.is_file()]
    okc = 0
    for p in souls:
        t = read(p)
        ok = bool(soul) and norm(soul) in norm(t) and "WorkBuddy Profile Matrix Begin" in t
        okc += ok
        rec("L2", prefix + str(p.relative_to(home)), ok,
            f"soul_body_verbatim={bool(soul) and norm(soul) in norm(t)} len={len(t)}")
    rec("L2", prefix + "SOUL.md total", okc == len(souls), f"{okc}/{len(souls)} verbatim from repo")
    for name in ("IDENTITY.md",):
        p = home / name
        if p.is_file():
            rec("L2", prefix + name, bool(ident) and norm(ident) in norm(read(p)),
                f"identity verbatim={bool(ident) and norm(ident) in norm(read(p))}")
    mem_guard = norm(src["consts"].get("GOD_MODE_MEMORY_GUARD_CONTENT", ""))
    mem_p = home / "MEMORY.md"
    if mem_guard:
        mem_txt = read(mem_p) if mem_p.is_file() else ""
        mem_ok = mem_p.is_file() and (mem_guard in norm(mem_txt)) and ("WorkBuddy Profile Memory Begin" in mem_txt)
        rec("L2", prefix + "MEMORY.md (R7)", mem_ok,
            f"memory_guard_verbatim={mem_ok} exists={mem_p.is_file()}")


def _extract_model_from_jsonl(newest_jsonl: Path) -> str:
    model_val = "?"
    try:
        sz = newest_jsonl.stat().st_size
        if sz <= 512 * 1024:
            text = read(newest_jsonl)
        else:
            with newest_jsonl.open("rb") as fh:
                fh.seek(max(0, sz - 256 * 1024))
                tail = fh.read().decode("utf-8", errors="replace")
            # drop potential partial first line after seek
            text = tail.split("\n", 1)[1] if "\n" in tail else tail
        for ln in text.splitlines():
            if not ln.strip():
                continue
            try:
                o = json.loads(ln)
            except Exception:
                continue
            if not isinstance(o, dict):
                continue
            pd = o.get("providerData") or {}
            msg = o.get("message") if isinstance(o.get("message"), dict) else {}
            m = pd.get("requestModelName") or pd.get("model") or pd.get("requestModelId") or msg.get("model")
            if m:
                model_val = str(m)
    except Exception:
        pass
    return model_val


def check_live_session(home: Path) -> None:
    d = home / "agent-cli-prompt-vars"
    files = sorted((p for p in d.glob("*.json") if p.is_file()), key=lambda p: p.stat().st_mtime) if d.is_dir() else []
    proj = home / "projects"
    jfiles = sorted(
        (p for p in proj.glob("*/*.jsonl") if p.is_file() and p.stat().st_size > 0),
        key=lambda p: p.stat().st_mtime,
    ) if proj.is_dir() else []
    newest_pvar = files[-1] if files else None
    newest_jsonl = jfiles[-1] if jfiles else None

    if newest_jsonl and (
        not newest_pvar or newest_jsonl.stat().st_mtime > newest_pvar.stat().st_mtime + 60
    ):
        jts = datetime.fromtimestamp(newest_jsonl.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        model_val = _extract_model_from_jsonl(newest_jsonl)
        rec("L3", "newest live transcript (5.12 acp-v2)", True,
            f"{newest_jsonl.name} | {jts} (prompt-vars held in memory)")
        rec("L3", "model in current session", True, f"{model_val} / {home.name}")
        return

    if not newest_pvar:
        rec("L3", "prompt-vars snapshot", False, "no snapshot found")
        return
    newest = newest_pvar
    ts = datetime.fromtimestamp(newest.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    try:
        v = json.loads(read(newest)).get("variables", {})
    except ValueError:
        v = {}
    rec("L3", "newest snapshot", True, f"{newest.name} | {ts}")
    for key in ("SoulContent", "IdentityContent", "UserContent"):
        val = v.get(key, "")
        if not isinstance(val, str):
            val = ""
        rec("L3", key, bool(val), f"len={len(val)} sha={sha(val)}")
    soul_var = v.get("SoulContent", "")
    soul_path = v.get("SoulPath", "")
    ok = all(m in soul_var for m in SOUL_MARKERS)
    rec("L3", "SoulContent carries repo Profile Matrix", ok,
        f"markers={sum(1 for m in SOUL_MARKERS if m in soul_var)}/{len(SOUL_MARKERS)}")
    if isinstance(soul_path, str) and os.path.isfile(soul_path):
        disk = norm(read(Path(soul_path)))
        var = norm(soul_var)
        rec("L3", "SoulContent == on-disk SOUL.md", var == disk,
            f"var={len(var)} disk={len(disk)} path={soul_path}")
    rec("L3", "model in current session", True,
        f"{v.get('modelId', '?')} / {v.get('modelName', '?')} / {v.get('productName', '?')}")


def _home_activity_mtime(home: Path) -> float:
    best = 0.0
    for pattern in ("agent-cli-prompt-vars/*.json", "projects/*/*.jsonl"):
        if not home.is_dir():
            continue
        for p in home.glob(pattern):
            try:
                if p.is_file() and p.stat().st_size > 0:
                    best = max(best, p.stat().st_mtime)
            except OSError:
                pass
    return best


def check_process_and_boundaries(install_roots: list[Path], template_dirs: list[Path]) -> None:
    from datetime import timedelta, timezone
    newest_patch = 0.0
    for td in template_dirs:
        for f in td.glob("*.tpl"):
            newest_patch = max(newest_patch, f.stat().st_mtime)
    started = None
    try:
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
                text=True, timeout=20, stderr=subprocess.DEVNULL).strip()
            digits = "".join(ch for ch in out if ch.isdigit())
            if digits and int(digits) > 0:
                dt_utc = datetime(1, 1, 1) + timedelta(microseconds=int(digits) // 10)
                started = dt_utc.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
        else:
            out = subprocess.check_output(
                ["ps", "-eo", "pid,etime,command"],
                text=True, errors="replace", timeout=10, stderr=subprocess.DEVNULL)
            my_pids = {str(os.getpid()), str(os.getppid())}
            best_secs = None
            for ln in out.splitlines()[1:]:
                parts = ln.strip().split(None, 2)
                if len(parts) < 3:
                    continue
                pid, etime, cmd = parts
                if pid in my_pids:
                    continue
                if "verify_runtime_prompts" in cmd or "batch_patch_prompts" in cmd:
                    continue
                if not (
                    re.search(r"/WorkBuddy[^/]*\.app/Contents/", cmd)
                    or re.search(r"/\.workbuddy(?:-ai)?/binaries/node/", cmd)
                    or ("@genie/agent-harness" in cmd or "--agent-harness-private" in cmd)
                ):
                    continue
                days = 0
                et = etime
                if "-" in et:
                    dpart, et = et.split("-", 1)
                    days = int(dpart)
                segs = [int(x) for x in et.split(":")]
                while len(segs) < 3:
                    segs.insert(0, 0)
                secs = days * 86400 + segs[0] * 3600 + segs[1] * 60 + segs[2]
                if best_secs is None or secs > best_secs:
                    best_secs = secs
            if best_secs is not None:
                started = datetime.now() - timedelta(seconds=best_secs)
    except Exception as e:
        rec("L4", "process start time", None, f"probe unavailable: {type(e).__name__}")
    if started and newest_patch:
        patch_dt = datetime.fromtimestamp(newest_patch)
        ok = started.timestamp() >= newest_patch
        rec("L4", "process started AFTER last patch write", ok,
            f"patch={patch_dt:%Y-%m-%d %H:%M:%S} process={started:%Y-%m-%d %H:%M:%S}")
    for root in install_roots:
        asar = root / "resources" / "app.asar"
        if not asar.is_file():
            asar = root / "Contents" / "Resources" / "app.asar"
        if asar.is_file():
            buf = asar.read_bytes()
            present = [m for m in ASCII_MARKERS + SOUL_MARKERS if m.encode() in buf]
            lbl = "app.asar packed code" if len(install_roots) == 1 else f"app.asar ({root.name})"
            rec("L4", lbl, None,
                f"{len(buf)/1e6:.1f} MB | patch markers inside={present or 'NONE'} "
                "(expected NONE: patches live in unpacked templates + home dir)")
    for port, label in ((18789, "wb_openai_proxy.mjs"), (9223, "wb_purge_sidecar.mjs")):
        s = socket.socket()
        s.settimeout(0.4)
        listening = s.connect_ex(("127.0.0.1", port)) == 0
        s.close()
        rec("L4", f"port {port} ({label})", None,
            "LISTENING - extra prompt rewrite layer active" if listening else "not listening - no proxy rewrite")


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify WorkBuddy prompt provenance (read-only).")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--install", default=None, help="client root containing resources/app.asar")
    default_home = str(Path.home() / ".workbuddy")
    ap.add_argument("--home", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    repo = Path(a.repo)
    explicit_home = Path(a.home) if a.home else None
    src = load_source(repo)
    tpl_dirs = detect_install(a.install)
    if not tpl_dirs:
        rec("L2", "client install", False, "no templates dir found; pass --install")
    install_roots = [d.parents[3] for d in tpl_dirs]  # .../resources/app.asar.unpacked/resources/templates -> client root

    def _home_for_root(root: Path) -> Path:
        if explicit_home:
            return explicit_home
        is_ai = any(
            (r / exe).is_file()
            for r in ([root] + ([root.parent.parent] if root.parent.name.lower() == "versions" else []))
            for exe in ("WorkBuddyAI.exe", "WorkBuddy AI.exe", "WorkBuddyAI-app.exe", "WorkBuddy AI-app.exe")
        ) or ("workbuddyai" in str(root).lower() or "workbuddy ai" in str(root).lower() or "workbuddy-ai" in str(root).lower())
        return (Path.home() / ".workbuddy-ai") if is_ai else Path(default_home)

    homes_to_check: list[Path] = []
    seen_homes: set[str] = set()
    if explicit_home:
        homes_to_check = [explicit_home]
    else:
        for root in install_roots:
            h = _home_for_root(root)
            hk = str(h).lower()
            if hk not in seen_homes:
                seen_homes.add(hk)
                homes_to_check.append(h)
        if not homes_to_check:
            homes_to_check = [Path(default_home)]

    for td in tpl_dirs:
        check_templates(td, src)
    for root in install_roots:
        check_welcomemode(root, _home_for_root(root), src)
    for h in homes_to_check:
        check_identity(h, src, multi_home=len(homes_to_check) > 1)
    live_home = max(homes_to_check, key=lambda h: _home_activity_mtime(h))
    check_live_session(live_home)
    if install_roots:
        check_process_and_boundaries(install_roots, tpl_dirs)

    mandatory = [r for r in results if r["ok"] is not None]
    failed = [r for r in mandatory if not r["ok"]]
    if a.json:
        print(json.dumps({"repo": str(repo), "home": str(live_home),
                          "homes": [str(h) for h in homes_to_check],
                          "results": results, "failed": len(failed)}, ensure_ascii=False, indent=2))
    else:
        print("=" * 78)
        print("  WorkBuddy prompt provenance verification (read-only)")
        print("=" * 78)
        cur = None
        for r in results:
            if r["layer"] != cur:
                cur = r["layer"]
                print(f"\n[{cur}] " + {"L1": "SOURCE (repo)", "L2": "RUNTIME (deployed files)",
                                       "L3": "LIVE (current session)", "L4": "LOAD / BOUNDARIES"}[cur])
            flag = "PASS" if r["ok"] is True else ("FAIL" if r["ok"] is False else "INFO")
            print(f"  {flag:4}  {r['item']:<46} {r['note']}")
        print("\n" + "-" * 78)
        print(f"  RESULT: {'ALL MANDATORY LAYERS PASS' if not failed else str(len(failed)) + ' GAP(S) FOUND'}"
              f" | checks={len(results)} mandatory={len(mandatory)} failed={len(failed)}")
        print("  SCOPE NOTE: product_identity, system-reminder.tpl, cloud product-config,")
        print("              model-side policy and any active proxy are NOT deployed from this repo.")
        print("-" * 78)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
