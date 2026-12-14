#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""محرّكُ إصلاح انحراف السماع في المنشور — يُجري السلسلةَ اليدويّةَ الناجحة (‏«حارس مصحفك» 2026-11-24) آلياً.

    python tools/ci_fleet/heard_engine.py plan            # يشتقّ الطابورَ من مسحٍ حيٍّ للدلو (لا من جدولٍ مكتوب)
    python tools/ci_fleet/heard_engine.py tick            # يتقدّم بكلّ عنصرٍ خطوةً واحدة ثمّ يخرج (يُستأنف بعد أيّ انقطاع)
    python tools/ci_fleet/heard_engine.py status          # يطبع الحالةَ نصّاً

**الوحدةُ فهرسٌ لا سورة** (‏أمر القائد 2026-12-03): كلُّ سور الفهرس المنحرفة تُثبَّت في مرشّحٍ واحد
(‏`pin_heard.py` متراكباً على مرشّحٍ سابق) وتُرقّى بترقيةٍ واحدة (‏`promote_atomic.py`).

**السلسلة لكلّ فهرس:**
 1. تثبيتٌ: لكلّ سورةٍ تُحسب آياتُها المنحرفة (‏status=dev في `heard_gate.surah_rows`) من الفهرس الحيّ وخريطة
    السماع المقيسة (‏`state-heard/` · بصمةُ صوتها = audioSha256 للسورة)، ويُثبَّت بدءُ كلٍّ منها على مرساتها المقيسة
    وحدَها بـ`pin_heard.py --map-state` (‏وحُرّاسُه كما هي: جودة ≥0.5 أو أداءٌ ≥0.7 · صعودُ الحدود · حكمُ السماع على
    السورة بعد التثبيت). سورةٌ ردّها `pin_heard` تبقى كالحيّ ويُكتب سببُها نصّاً.
 2. بنيويّ مجّانيّ (`run.py --struct-only`) قبل إنفاق أيّ ملح.
 3. البوّابات: مطالع · أربعةُ ملوح (‏rs1..rs4) · بوّابةُ السماع · الإحصاءُ الشامل — بإطلاقٍ واحدٍ لكلّ سير.
 4. حين تنتهي: `promote.py --only` (عرضٌ) فإن قال «جاهز» (‏أو «الهدف مجمَّد» وحدَه) فـ`promote_atomic.py`
    (‏رفعُ التجميد · الترقية بحُرّاسها · إعادةُ التجميد في عمليّةٍ واحدة). «تشخيص الكتالوج يصف فهرساً آخر» ⇒ `diagnosis.yml`.
 5. تحقّقٌ: قياسُ سماعٍ **جديدٌ** للسور المرقّاة (‏`heard_pub.yml` force) ثمّ عدُّ المنحرف على الحيّ الجديد — لا يُعلَن إصلاحٌ قبله.

⛔ لا يمسّ حارساً ولا عتبةً (‏5٪ باقيةٌ في `promote.py`) ولا يستعمل `--allow-truncated` ولا `--override`.
⛔ لا يُطلق والأسطولُ ≥ 20 تشغيلة (‏in_progress+queued+pending)، ولا أكثرَ من `HEARD_ENGINE_ACTIVE` فهارس معاً.
⛔ يتوقّف (‏`halted`) بعد `HEARD_ENGINE_MAX_FAILS` إخفاقاتٍ متتالية بلا نجاح، فلا يحرق حوسبةً على عطبٍ منهجيّ.
الحالةُ في `ops/heard_engine/state.json` (‏في المستودع لا في الذاكرة).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                              # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "ops" / "heard_engine" / "state.json"
sys.path.insert(0, str(ROOT / "tools" / "index_qa"))

REPO = os.environ.get("GITHUB_REPOSITORY", "mwqwf/rafiq-align-ci")
MIN_WORST_MS = int(os.environ.get("HEARD_ENGINE_MIN_WORST_MS", "10000"))
FLEET_MAX = int(os.environ.get("HEARD_ENGINE_FLEET_MAX", "20"))
MAX_ACTIVE = int(os.environ.get("HEARD_ENGINE_ACTIVE", "3"))
MAX_FAILS = int(os.environ.get("HEARD_ENGINE_MAX_FAILS", "6"))
REPLAN_S = 6 * 3600
GATE_TIMEOUT_S = 5 * 3600
SALTS = ("rs1", "rs2", "rs3", "rs4")
DIAG_STALE = "تشخيص الكتالوج يصف فهرساً آخر"
DIAG_MAX_WAITS = 8
KEY_RE = re.compile(r"timings/[a-z]+/[A-Za-z0-9_]+\.jz")
WITNESS_WF = "whisper_witness.yml"
WITNESS_PAD_MS = 3000
WITNESS_MAX_SPAN_MS = 120000                                     # حدُّ نافذة whisper_witness (‏120ث)
WITNESS_MAX_ROUNDS = 2
WITNESS_TIMEOUT_S = 2 * 3600
WITNESS_STAGES = ("witness_launch", "witnessing")
AYAHS_RE = re.compile(r"الآيات ([0-9,]+)")
PIN_OUT_RE = re.compile(r"إلى (timings-staging/\S+?\.jz) \((\d+) بايت · بصمة ([0-9a-f]{12})\)")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch(iso):
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


# ───────────────────────────── الحالة ─────────────────────────────
def new_state():
    return {"version": 1, "paused": False, "halted": None, "scope": None, "riwayat": ["hafs"], "plannedAt": None, "failStreak": 0,
            "stats": {"fixedSurahs": 0, "failedSurahs": 0, "promotedIndexes": 0}, "items": {}}


def load_state(path=STATE_PATH):
    try:
        st = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return new_state()
    st.setdefault("riwayat", ["hafs"])
    return st


def save_state(st, path=STATE_PATH):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def log(item, msg):
    ev = item.setdefault("events", [])
    ev.append(f"{now_iso()} {msg}")
    del ev[:-40]
    item["updatedAt"] = now_iso()
    print(f"   [{item['key'].split('/')[-1]}] {msg}")


# ───────────────────────────── التخطيط (دوالّ صرفة) ─────────────────────────────
def plan_surah(starts, cmap, n_ayahs, min_worst_ms=MIN_WORST_MS, skip=(), wit_ayahs=()):
    """خطّةُ تثبيت سورةٍ: {surah.., pins:{آية: بدء}, lastEnd, worstMs, dev} أو None.

    `starts` {آية: بدءٌ منشور} · `cmap` خريطةٌ مضغوطة (‏heard_gate.compact_map). الآياتُ المنحرفة = status=dev
    (‏TOL_MS) وهي كلُّها مقيسةٌ بجودةٍ ≥ MIN_Q بتعريفها، فلكلٍّ مرساةٌ يُثبَّت عليها."""
    import heard_gate as H
    rows = H.surah_rows(starts, cmap)
    dev = [r for r in rows if r["status"] == "dev"]
    # ⭐ 2026-12-14: آياتٌ شهد لها Whisper (‏`wit_ayahs` · مرحلة الشاهد): تُضاف إلى الخطّة على مرساتها وإن كانت
    #    دون شرط الجودة، إن خالف بدؤها المنشورُ مرساتَها > TOL_MS. ⛔ لا يُرخى شيء: pin_heard يقبلها بمسار
    #    `--witness-run` بشروطه كما هي (‏تطابقُ الكلمات · اتّفاقُ الشاهدين ≤300م.ث · المدّة) أو يردّها.
    wset = set(wit_ayahs)
    weak = [r for r in rows if r["ayah"] in wset and r["status"] == "unmeasured" and r["anchorMs"] is not None
            and abs(int(r["startMs"]) - int(r["anchorMs"])) > H.TOL_MS]
    if not dev and not weak:
        return None
    worst = max([abs(r["devMs"]) for r in dev] + [abs(int(r["startMs"]) - int(r["anchorMs"])) for r in weak])
    if worst < min_worst_ms and not weak:
        return None
    pins = {r["ayah"]: int(r["anchorMs"]) for r in dev + weak}
    skip = [a for a in skip if a not in wset]
    # ⭐ 2026-12-11: `skip` آياتٌ لا تُثبَّت لأنّ تثبيتَها يمسّ نهايةَ سابقةٍ مرساتُها ضعيفةٌ ولم يشهد لها Whisper
    #    (‏ردّته بوّابةُ السماع في الترقية). تبقى كالحيّ وتُسمّى، والحارسُ كما هو.
    skipped = sorted(a for a in pins if a in set(skip))
    for a in skipped:
        del pins[a]
    # ⭐ 2026-12-10: مرساةٌ تتخطّى بدءَ جارتها غيرِ المثبَّتة (‏أو تسبقُ سابقتَها) لا يقبلها حارسُ الصعود في pin_heard،
    # فكان يردّ السورةَ كلَّها (‏~20 فهرساً). تُسقَط تلك المرساةُ وحدَها من الخطّة وتبقى آيتُها كالحيّ وتُسمّى،
    # ويُثبَّت الباقي. لا حارسَ يُرخى: كلُّ ما يُرسَل صاعدٌ أصلاً.
    eff = {r["ayah"]: pins.get(r["ayah"], int(r["startMs"])) for r in rows}
    dropped = list(skipped)
    while True:
        order = sorted(eff)
        bad = next((a for i, a in enumerate(order) if a in pins and (
            (i and pins[a] <= eff[order[i - 1]]) or (i + 1 < len(order) and pins[a] >= eff[order[i + 1]]))), None)
        if bad is None:
            break
        dropped.append(bad)
        del pins[bad]
        eff[bad] = int(next(r["startMs"] for r in rows if r["ayah"] == bad))
    if not pins:
        return None
    last_end = None
    if n_ayahs in pins:
        rec = (cmap.get("anchors") or {}).get(str(n_ayahs))
        if rec and rec[0]:
            last_end = int(rec[0][1])
    return {"dev": len(dev) + len(weak), "worstMs": worst, "pins": {str(a): v for a, v in sorted(pins.items())},
            "lastEnd": last_end, "dropped": sorted(dropped)}


def plan_index(key, idx, rep, live_sha, skip=None, wit=None):
    """خطّةُ فهرسٍ منشور: سورُه المنحرفة (‏خريطتُها مقيسةٌ على صوتها نفسِه). يُرجع None إن لم يكن منحرفاً."""
    import heard_gate as H
    import index_fields as I
    from drop_surah import SURAH_AYAHS
    cs = H.by_surah(idx["entries"])
    present = sorted(cs)
    try:
        sha_of = I.sha_by_surah(idx, present)
    except I.IndexFieldError:
        return None
    maps = {int(k): v for k, v in (rep.get("maps") or {}).items()}
    out = {}
    for s in present:
        m = maps.get(s)
        if not m or m.get("sha256") != sha_of.get(s):
            continue
        refs = {v[2] for v in cs[s].values()}
        if len(refs) != 1 or m.get("fileRef") not in refs:
            continue
        pl = plan_surah({a: v[0] for a, v in cs[s].items()}, m, SURAH_AYAHS[s - 1],
                        skip=[int(a) for a in (skip or {}).get(str(s), ())],
                        wit_ayahs=[int(a) for a in (wit or {}).get(str(s), ())] if str(s) in (wit or {}).get("_runs", {}) else ())
        if pl:
            out[str(s)] = pl
    if not out:
        return None
    worst = max(v["worstMs"] for v in out.values())
    return {"key": key, "liveSha8": live_sha[:8], "worstMs": worst,
            "totalDev": sum(v["dev"] for v in out.values()), "surahs": out}


def scan_live(ops):
    """مسحٌ حيٌّ: كلُّ تقرير state-heard مقابلَ الفهرس المنشور المسمّى فيه. يُرجع قائمةَ خطط الفهارس."""
    import gzip
    import hashlib
    import heard_gate as H
    cl, b = ops.s3()
    keys = []
    for page in cl.get_paginator("list_objects_v2").paginate(Bucket=b, Prefix=H.STATE_PREFIX):
        keys += [o["Key"] for o in page.get("Contents", []) if o["Key"].endswith(".json")]
    plans = []
    for sk in sorted(keys):
        try:
            rep = json.loads(cl.get_object(Bucket=b, Key=sk)["Body"].read())
            key = rep.get("src") or ""
            if not KEY_RE.fullmatch(key):
                continue
            body = cl.get_object(Bucket=b, Key=key)["Body"].read()
            pl = plan_index(key, json.loads(gzip.decompress(body)), rep, hashlib.sha256(body).hexdigest())
            if pl:
                plans.append(pl)
        except Exception as ex:                                    # noqa: BLE001
            print(f"⚠️ {sk}: {type(ex).__name__}: {ex}")
    plans.sort(key=lambda p: (-p["worstMs"], -p["totalDev"]))
    return plans


def riwaya_ok(st, key):
    """نطاقُ الروايات (‏`riwayat` في الحالة؛ تقسيمُ القائد 2026-12-04: هذا الخيطُ حفصٌ وحدَه). None = الكلّ."""
    allow = st.get("riwayat")
    return not allow or key.split("/")[1] in allow


def merge_plan(st, plans):
    """يدمج المسحَ في الحالة: الجديدُ يُضاف، والمنتهي (‏لم يعد منحرفاً) يُوسَم، والفاشلُ لا يُعاد ما لم يتبدّل الحيّ."""
    seen = set()
    for p in plans:
        if not riwaya_ok(st, p["key"]):
            # خارجَ نطاق الروايات: لا يُوسَم «منتهياً» زوراً (‏عطبٌ مقيس 2026-12-04)؛ ومن وُسم كذلك (‏لم يُجرَّ ولم يُرقَّ) يُعاد إلى الطابور
            old = st["items"].get(p["key"])
            if old is not None:
                seen.add(p["key"])
                if old["stage"] == "done" and not old.get("attempts") and not old.get("promotedAt"):
                    old.update(stage="queued", worstMs=p["worstMs"], totalDev=p["totalDev"],
                               surahs=sorted(int(x) for x in p["surahs"]), liveSha8=p["liveSha8"])
                    log(old, "أُعيد إلى الطابور: وُسم منتهياً زوراً خارجَ نطاق الروايات")
            continue
        seen.add(p["key"])
        it = st["items"].get(p["key"])
        if it is None:
            st["items"][p["key"]] = {"key": p["key"], "stage": "queued", "worstMs": p["worstMs"],
                                     "totalDev": p["totalDev"], "surahs": sorted(int(s) for s in p["surahs"]),
                                     "liveSha8": p["liveSha8"], "attempts": 0, "events": []}
            continue
        if it["stage"] in ("done", "failed") and it.get("liveSha8") != p["liveSha8"] and it.get("attempts", 0) < 2:
            it.update(stage="queued", worstMs=p["worstMs"], totalDev=p["totalDev"],
                      surahs=sorted(int(s) for s in p["surahs"]), liveSha8=p["liveSha8"])
            log(it, "أُعيد إلى الطابور: تبدّل الحيّ وما زال فيه انحراف")
        elif it["stage"] == "queued":
            it.update(worstMs=p["worstMs"], totalDev=p["totalDev"], surahs=sorted(int(s) for s in p["surahs"]),
                      liveSha8=p["liveSha8"])
    for k, it in st["items"].items():
        if k not in seen and it["stage"] == "queued" and riwaya_ok(st, k):
            it["stage"] = "done"
            log(it, "لا انحرافَ ≥ الحدّ في الحيّ الآن")
    st["plannedAt"] = now_iso()
    return st


# ───────────────────────────── العمليّات (قابلةٌ للمحاكاة) ─────────────────────────────
class Ops:
    """كلُّ ما يمسّ الخارج: gh · أدوات بايثون · الدلو."""

    def gh(self, *args):
        p = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return p.returncode, p.stdout, p.stderr

    def tool(self, rel, *args, timeout=3000):
        p = subprocess.run([sys.executable, str(ROOT / rel), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(ROOT), timeout=timeout)
        return p.returncode, (p.stdout or "") + (("\n[stderr]\n" + p.stderr) if p.stderr else "")

    def s3(self):
        from run import s3
        return s3()

    def live(self, key):
        import gzip
        import hashlib
        cl, b = self.s3()
        body = cl.get_object(Bucket=b, Key=key)["Body"].read()
        return json.loads(gzip.decompress(body)), hashlib.sha256(body).hexdigest()

    def state_report(self, key):
        import heard_gate as H
        cl, b = self.s3()
        return json.loads(cl.get_object(Bucket=b, Key=H.state_key(key))["Body"].read())

    # ‏gh api مساعدات
    def fleet_count(self):
        n = 0
        for st in ("in_progress", "queued", "pending"):
            rc, out, _ = self.gh("api", f"repos/{REPO}/actions/runs?status={st}&per_page=1", "--jq", ".total_count")
            if rc != 0:
                return 10 ** 6                                      # لا يُعرف العدّ ⇒ لا إطلاق
            n += int(out.strip() or 0)
        return n

    def runs(self, wf):
        rc, out, _ = self.gh("api", f"repos/{REPO}/actions/workflows/{wf}/runs?per_page=60", "--jq",
                             '[.workflow_runs[] | {id, status, conclusion, title: .display_title, at: .created_at}]')
        return json.loads(out) if rc == 0 and out.strip() else []

    def steps(self, run_id):
        """خطواتُ وظائف تشغيلةٍ [{name, status}] أو None إن تعذّرت القراءة."""
        rc, out, _ = self.gh("api", f"repos/{REPO}/actions/runs/{run_id}/jobs?per_page=50", "--jq",
                             "[.jobs[].steps[]? | {name, status}]")
        try:
            return json.loads(out) if rc == 0 and out.strip() else None
        except ValueError:
            return None

    def dispatch(self, wf, **inputs):
        args = ["workflow", "run", wf, "--repo", REPO]
        for k, v in inputs.items():
            args += ["-f", f"{k}={v}"]
        rc, _, err = self.gh(*args)
        return rc == 0, err.strip()[:200]


# ───────────────────────────── مراحل العنصر ─────────────────────────────
def pin_item(ops, it):
    """التثبيتُ المتراكب: مرشّحٌ واحدٌ لكلّ سور الفهرس المنحرفة. يُرجع True إن وُلد مرشّح."""
    key = it["key"]
    idx, live_sha = ops.live(key)
    rep = ops.state_report(key)
    wruns = it.get("witnessRuns") or {}
    wit = dict(it.get("witnessAyahs") or {}, _runs=wruns)
    plan = plan_index(key, idx, rep, live_sha, skip=it.get("skipPins"), wit=wit)
    if not plan and it.get("skipPins"):
        it.update(stage="failed", reason="بعد استثناء ما ردّته بوّابةُ السماع (‏مرساةٌ ضعيفةٌ بلا شاهد) لم يبقَ ما يُثبَّت: "
                  + json.dumps(it["skipPins"], ensure_ascii=False)[:200])
        log(it, it["reason"])
        return False
    if not plan:
        it["stage"] = "done"
        log(it, "لا انحرافَ ≥ الحدّ الآن — لا شيءَ يُثبَّت")
        return False
    cur_key, cur_sha8 = key, live_sha[:8]
    it["liveSha8"] = live_sha[:8]
    results = {}
    for s in sorted(int(x) for x in plan["surahs"]):
        pl = plan["surahs"][str(s)]
        pins = ",".join(f"{a}:{ms}" for a, ms in pl["pins"].items())
        if pl.get("dropped"):
            log(it, f"س{s}: مراسي الآيات {pl['dropped']} تخالف صعودَ جاراتها — تبقى كالحيّ")
        reason = (f"انحرافُ السماع في المنشور (محرّك heard_engine): س{s} {pl['dev']} آيةً أقصاها {pl['worstMs'] / 1000:.0f}ث؛ "
                  "تثبيتُ بدء كلٍّ منها على مرساتها المقيسة في خريطة السماع (state-heard) بشروط pin_heard كما هي، بلا إرخاء حارسٍ ولا عتبة.")
        args = ["--key", cur_key, "--sha", cur_sha8, "--surah", str(s), "--map-state", key,
                "--pin", pins, "--reason", reason, "--yes"]
        if pl.get("lastEnd"):
            args[8:8] = ["--last-end", str(pl["lastEnd"])]
        if wruns.get(str(s)):
            args[8:8] = ["--witness-run", str(wruns[str(s)])]
        rc, out = ops.tool("tools/index_qa/pin_heard.py", *args)
        m = PIN_OUT_RE.search(out)
        if rc == 0 and m and "✅" in out:
            cur_key, cur_sha8 = m.group(1), m.group(3)[:8]
            results[s] = "pinned"
            log(it, f"س{s}: ثُبّتت {pl['dev']} آيةً → {cur_key.split('/')[-1]}")
        else:
            why = next((l.strip() for l in reversed(out.splitlines()) if "⛔" in l), out.strip().splitlines()[-1] if out.strip() else "؟")
            results[s] = "failed: " + why[:300]
            log(it, f"س{s}: بقيت كالحيّ — {why[:300]}")
    it["surahResults"] = {str(k): v for k, v in results.items()}
    ok = sorted(s for s, v in results.items() if v == "pinned")
    st_failed = len(results) - len(ok)
    it["pendingFailed"] = st_failed
    if not ok:
        it["stage"] = "failed"
        it["reason"] = "كلُّ السور ردّها pin_heard: " + "; ".join(f"س{k}: {v[8:120]}" for k, v in results.items())
        to_witness(it)
        return False
    it.update(stage="struct", cand=cur_key, candSha8=cur_sha8, fixedSurahs=ok, liveSha8=live_sha[:8], candAt=now_iso())
    return True


def struct_item(ops, it):
    rc, out = ops.tool("tools/index_qa/run.py", "--struct-only", it["cand"])
    if "بنيوياً سليم" in out:
        it["stage"] = "gate_launch"
        log(it, "الفحص البنيويّ سليم")
        return
    if approved_struct_hold(it["cand"], out):
        it["stage"] = "gate_launch"
        log(it, "الفحص البنيويّ: موقوفٌ لإسقاطٍ معلَنٍ له صفُّ موافقة المالك لهذا المرشّح — تُطلق البوّابات كاملة")
        return
    bad = [l.strip() for l in out.splitlines() if "⛔" in l or "حكم" in l][-3:]
    it.update(stage="failed", reason="رُدّ بنيوياً: " + " | ".join(bad)[:400])
    log(it, it["reason"])


HOLD_RE = re.compile(r"الحكم: موقوف — قرارُ منتَجٍ مطلوب: سورٌ محذوفةٌ \*\*بإعلانٍ وسبب\*\*: \[([\d, ]+)(\]?)")


def approved_struct_hold(cand, out, approvals=None):
    """«موقوف» البنيويّ لسببٍ واحد: إسقاطٌ معلَنٌ سورُه كلُّها في صفّ موافقة المالك **لمفتاح هذا المرشّح**
    (‏ops/OWNER_DROP_APPROVALS.json · `promote.load_drop_approvals`). لا يتخطّى شيئاً في الترقية: `approved_drop`
    هناك يعيد الشرطَ نفسَه، وسائرُ الحرّاس بعده كما هي. ⛔ أيُّ «مرفوض» أو سببِ قرارٍ آخر ⇒ لا."""
    m = HOLD_RE.search(out or "")
    if not m or "مرفوض" in out or out.count("قرارُ منتَجٍ مطلوب") != 1:
        return False
    nums = [x for x in m.group(1).replace(" ", "").split(",") if x]
    if not m.group(2) and nums:
        nums = nums[:-1]          # الحكمُ يُقصّ عند 120 حرفاً: آخرُ رقمٍ قد يكون مبتوراً (‏والترقيةُ تعيد الفحصَ كاملاً بـdeclaredDrops)
    drops = {int(x) for x in nums}
    if approvals is None:
        sys.path.insert(0, str(ROOT / "tools" / "index_qa"))
        import promote                                                # noqa: E402
        approvals = promote.load_drop_approvals()
    ok = approvals.get(cand) or frozenset()
    return bool(drops) and drops <= set(ok)


def approved_allow_truncated(cand, approvals=None):
    """نصُّ `--allow-truncated` لهذا المرشّح: سورُ صفّ موافقة المالك له وحدَها (‏`promote.py` يتقاطع معه بالصفّ نفسِه، فلا يُرخى
    حارسٌ). بلا صفٍّ ⇒ لا وسيط. وبدونه يردّ حارسُ الوراثة الحجبَ المؤقّتَ (OTHER/TIMING_UNDER_REPAIR) بـ«بيان سبب الغياب مفقود»."""
    if approvals is None:
        sys.path.insert(0, str(ROOT / "tools" / "index_qa"))
        import promote                                                # noqa: E402
        approvals = promote.load_drop_approvals()
    ok = sorted(approvals.get(cand) or ())
    return ",".join(str(x) for x in ok)


INHERIT_REFUSAL = "بيان سبب الغياب الموروث مفقود أو تبدل"


def revive_approved_holds(st, approvals=None):
    """ما رُدّ بنيوياً بـ«موقوف» لإسقاطٍ معلَن ثمّ كُتب له صفُّ موافقة المالك يُعاد إلى الفحص البنيويّ مرّةً واحدة."""
    for it in st["items"].values():
        if it.get("stage") != "failed" or not it.get("cand"):
            continue
        r = (it.get("reason") or "").replace(" | ", "\n")
        tail = it.get("promoteTail") or ""
        if "holdRevived" not in it and approved_struct_hold(it["cand"], r, approvals):
            to, why = "struct", "أُعيد إلى الفحص البنيويّ: كُتب صفُّ موافقة المالك لإسقاطه المعلَن (مطابقٌ للمنشور)"
        elif INHERIT_REFUSAL in tail and "heldAllow" not in it and approved_allow_truncated(it["cand"], approvals):
            it["heldAllow"] = True
            to, why = "promoting", "أُعيد إلى الترقية: حارسُ الوراثة يشترط --allow-truncated بسور صفّ الموافقة وقد صار يُمرَّر"
        elif "holdRevived" not in it and "بلا صفّ موافقةٍ في OWNER_DROP_APPROVALS" in tail and not weak_skips(tail):
            if approvals is None:
                sys.path.insert(0, str(ROOT / "tools" / "index_qa"))
                import promote                                            # noqa: E402
                approvals = promote.load_drop_approvals()
            m = re.search(r"سوراً أو رموزاً جديدة \[([\d, ]+)\]", tail)
            need = {int(x) for x in m.group(1).replace(" ", "").split(",") if x} if m else set()
            if not need or not need <= set(approvals.get(it["cand"]) or ()):
                continue
            to, why = "promoting", "أُعيد إلى الترقية: كُتب صفُّ موافقة المالك للسور التي طلبها الحارس"
        else:
            continue
        if it.pop("_counted", None):
            st["stats"]["failedSurahs"] -= len(it.get("surahs") or [])
        it.pop("reason", None)
        it.update(stage=to, holdRevived=True, noStreak=True)
        if to == "promoting":
            it["diagWaits"] = it.get("diagWaits", 0)
        log(it, why)


GATES = (("openers.yml", {"limit": "1"}),
         ("heard_gate.yml", {}),
         ("splice_census.yml", {"parallel_surahs": "true"}),
         *[("audio_qa.yml", {"limit": "1", "seed_salt": s}) for s in SALTS])


def gate_launch(ops, it):
    if ops.fleet_count() >= FLEET_MAX:
        log(it, f"الأسطول ≥ {FLEET_MAX}: لا إطلاق في هذه الجولة")
        return
    sent = []
    for wf, extra in GATES:
        ok, err = ops.dispatch(wf, only=it["cand"], **extra)
        if not ok:
            log(it, f"تعذّر إطلاق {wf}: {err}")
            return
        sent.append(f"{wf}:{extra.get('seed_salt', '')}")
    it.update(stage="gating", gatesAt=now_iso(), gatesSent=sent)
    log(it, f"أُطلقت {len(sent)} تشغيلات بوّابات")


def gate_status(ops, it):
    """(مكتمل؟، قائمة إخفاقات): يطابق التشغيلاتِ بعنوانها (‏يحوي مفتاحَ المرشّح) وزمنِ الإطلاق."""
    t0 = epoch(it["gatesAt"]) - 120
    need = {"openers.yml": 1, "heard_gate.yml": 1, "splice_census.yml": 1, "audio_qa.yml": len(SALTS)}
    done, fails = True, []
    for wf, n in need.items():
        mine = [r for r in ops.runs(wf) if it["cand"] in (r["title"] or "")
                and epoch(r["at"]) >= t0]
        fin = [r for r in mine if r["status"] == "completed"]
        if len(fin) < n:
            done = False
        fails += [f"{wf}#{r['id']}:{r['conclusion']}" for r in fin if r["conclusion"] != "success"]
    return done, fails


def gating(ops, it):
    done, fails = gate_status(ops, it)
    over = time.time() - epoch(it["gatesAt"]) > GATE_TIMEOUT_S
    if done or over:
        it["stage"] = "promote_check"
        it["checks"] = 0
        log(it, "اكتملت البوّابات" + (f" (إخفاقاتُ سيرٍ لا حكم: {fails})" if fails else "") if done else "انتهت مهلةُ البوّابات — يُقرأ الحكمُ من الدلو")


def promote_check(ops, it):
    rc, out = ops.tool("tools/index_qa/promote.py", "--only", it["cand"])
    ready = "✅ جاهز" in out
    frozen_only = "الهدف مجمَّد" in out
    if ready or frozen_only:
        it["stage"] = "promoting"
        log(it, "الحكمُ: جاهزٌ للترقية")
        return
    tail = "\n".join(l for l in out.splitlines() if "🔇" not in l)[-500:]
    it["checks"] = it.get("checks", 0) + 1
    if DIAG_STALE in out and not it.get("diagAt"):
        who = "/".join([it["key"].split("/")[1], it["key"].split("/")[2][:-3]])
        ok, err = ops.dispatch("diagnosis.yml", only=who)
        it["diagAt"] = now_iso()
        log(it, f"أُطلق diagnosis.yml لـ{who}" if ok else f"تعذّر إطلاق diagnosis.yml: {err}")
        return
    final = any(m in out for m in ("عطبٌ جسيم", "خلل بنيوي", "مبتورةٌ في المصدر"))
    if it["checks"] >= 8 or (final and it["checks"] >= 2):
        it.update(stage="failed", reason="ردّته الترقيةُ: " + tail.replace("\n", " | ")[-400:])
        log(it, it["reason"])
    else:
        log(it, f"لم يمرّ بعدُ ({it['checks']}/8): {tail.splitlines()[-1][:160] if tail else ''}")


PROMOTERS = ("agent_cmd.yml", "restore.yml", "keepalive.yml")


KEEPALIVE_PROMOTE_STEP = "رقِّ من عبر"


def promotion_busy(ops):
    """هل في الأسطول سيرٌ قد يُرقّي الآن؟ (‏قناةُ الأوامر · حلقةُ الاسترجاع · النبّاض) — لا ترقيةَ متزامنة (‏أمر القائد 2026-12-04).

    ⭐ 2026-12-04: النبّاضُ `keepalive.yml` جارٍ أغلبَ الوقت، فحجبُه كلَّه أوقف كلَّ ترقيةٍ خمسَ ساعات. ولا يُرقّي إلا في
    خطوة «رقِّ من عبر»، فيُعدّ مشغولاً **حين تجري تلك الخطوةُ وحدَها** (‏أو حين تتعذّر قراءةُ خطواته: الحيطةُ بالمجهول)."""
    busy = []
    for wf in PROMOTERS:
        live = [r for r in ops.runs(wf) if r["status"] == "in_progress"]
        if not live:
            continue
        if wf != "keepalive.yml":
            busy.append(wf)
            continue
        for r in live:
            steps = ops.steps(r["id"])
            if steps is None or any(KEEPALIVE_PROMOTE_STEP in (s.get("name") or "") and s.get("status") == "in_progress"
                                    for s in steps):
                busy.append(wf)
                break
    return busy


def promoting(ops, it):
    busy = promotion_busy(ops)
    if busy:
        log(it, f"تُؤجَّل الترقية: في الأسطول سيرٌ جارٍ قد يُرقّي {busy}")
        return
    reason = (f"انحرافُ السماع في المنشور: تثبيتُ بدء الآيات المنحرفة في السور {it.get('fixedSurahs')} على مراسيها المقيسة "
              f"(محرّك heard_engine) بعد اجتياز البنية والمطالع والملوح الأربعة والإحصاء الشامل وبوّابة السماع.")
    allow = approved_allow_truncated(it["cand"])
    rc, out = ops.tool("tools/ci_fleet/promote_atomic.py", it["cand"], it["liveSha8"], reason, *([allow] if allow else []),
                       timeout=3400)
    if rc == 0 and "✅ رُقّي" in out:
        it.update(stage="verify_launch", promotedAt=now_iso())
        log(it, "رُقّي")
        return
    why = next((l.strip() for l in reversed(out.splitlines()) if "⛔" in l), "؟")
    # مخرجُ الترقية المردودة يُسجَّل (‏قراءةٌ فقط؛ مُنقَّحاً بـredact في سير العمل) ليُعرف سببُ الردّ لا آخرُ سطرٍ منه
    it["promoteTail"] = out[-2500:]
    print(f"   [{it['key'].split('/')[-1]}] ترقيةٌ مردودة — ذيلُ مخرج promote_atomic:\n{out[-2500:]}")
    if "الأصلُ تبدّل" in out:
        it.update(stage="queued", attempts=it.get("attempts", 0) + 1)
        log(it, "تبدّل الحيّ قبل الترقية — يعاد من البداية")
        return
    # ⭐ 2026-12-10: عرضُ `promote_check` يقف عند «الهدف مجمَّد» قبل فحص التشخيص، فلا يظهر «تشخيصٌ قديم» إلا
    # داخل الترقية بعد رفع التجميد؛ وهناك يتخطّاه promote.py بـrc=0 فيُعاد التجميد. ذلك **انتظارٌ لا ردّ**
    # (‏19 فهرساً رُدّت به): يُطلق diagnosis.yml مرّةً ويُعاد المحاولةُ في النبضات التالية، والحارسُ كما هو.
    if DIAG_STALE in out:
        waits = it.get("diagWaits", 0) + 1
        it["diagWaits"] = waits
        if not it.get("diagAt"):
            who = "/".join([it["key"].split("/")[1], it["key"].split("/")[2][:-3]])
            ok, err = ops.dispatch("diagnosis.yml", only=who)
            it["diagAt"] = now_iso()
            log(it, f"أُطلق diagnosis.yml لـ{who}" if ok else f"تعذّر إطلاق diagnosis.yml: {err}")
        if waits < DIAG_MAX_WAITS:
            log(it, f"تُؤجَّل الترقية: تشخيص الكتالوج لم يُجدَّد بعد ({waits}/{DIAG_MAX_WAITS})")
            return
        why = f"⛔ {DIAG_STALE} بعد {waits} محاولات"
    skips = weak_skips(out)
    if skips and it.get("weakRetries", 0) < WEAK_MAX_RETRIES:
        apply_weak_skips(it, skips)
        log(it, f"ردّت بوّابةُ السماع آياتٍ ضعيفةَ المرساة بلا شاهد {skips} — يُعاد التثبيتُ بلا تثبيت تاليتها")
        return
    it.update(stage="failed", reason="تعذّرت الترقية: " + why[:300])
    log(it, it["reason"])


WEAK_RE = re.compile(r"س(\d+): \d+ آيةً مسّها التحويل ومرساتُها دون [\d.]+ بلا شاهد Whisper يشهد لنصّها في موضعها \(الآيات ([\d,]+)\)")
WEAK_MAX_RETRIES = 2


def weak_skips(out):
    """{سورة: [آياتٌ ضعيفةُ المرساة مسّها التحويل بلا شاهد]} من مخرج الترقية المردودة (‏heard_gate.weak_verdict)."""
    res = {}
    for m in WEAK_RE.finditer(out or ""):
        res.setdefault(m.group(1), set()).update(int(a) for a in m.group(2).split(",") if a)
    return {k: sorted(v) for k, v in res.items()}


def apply_weak_skips(it, skips):
    """الآيةُ الضعيفةُ تُمَسّ نهايتُها بتثبيت تاليتها ⇒ لا تُثبَّت التاليةُ في المحاولة الجديدة (‏تبقى كالحيّ)."""
    sp = {k: set(v) for k, v in (it.get("skipPins") or {}).items()}
    for s, ayahs in skips.items():
        sp.setdefault(s, set()).update(a + 1 for a in ayahs)
    it["skipPins"] = {k: sorted(v) for k, v in sorted(sp.items(), key=lambda kv: int(kv[0]))}
    it["weakRetries"] = it.get("weakRetries", 0) + 1
    for f in ("cand", "candSha8", "candAt", "checks", "gatesAt", "gatesSent", "diagAt", "diagWaits", "reason"):
        it.pop(f, None)
    it["stage"] = "queued"


def revive_weak(st):
    """مرّةً واحدة: ما ردّته بوّابةُ السماع في الترقية لآياتٍ ضعيفة المرساة قبل 2026-12-11 يُعاد بالاستثناء نفسِه."""
    for it in st["items"].values():
        if it.get("stage") != "failed" or "weakRetries" in it:
            continue
        skips = weak_skips(it.get("promoteTail"))
        if not skips:
            continue
        if it.pop("_counted", None):
            st["stats"]["failedSurahs"] -= len(it.get("surahs") or [])
        apply_weak_skips(it, skips)
        it["noStreak"] = True
        log(it, f"أُعيد إلى الطابور: ردُّ الترقية كان لآياتٍ ضعيفةِ المرساة {skips} — يُثبَّت الباقي بلا تاليتها")


def verify_launch(ops, it):
    if ops.fleet_count() >= FLEET_MAX:
        return
    sur = ",".join(str(s) for s in it["fixedSurahs"])
    ok, err = ops.dispatch("heard_pub.yml", key=it["key"], surahs=sur, force="true", rekey="true", shards="2")
    if ok:
        it.update(stage="verifying", verifyAt=now_iso())
        log(it, f"أُطلق قياسُ سماعٍ جديدٌ للسور {sur}")
    else:
        log(it, f"تعذّر إطلاق heard_pub: {err}")


def verifying(ops, it):
    t0 = epoch(it["verifyAt"]) - 120
    mine = [r for r in ops.runs("heard_pub.yml") if it["key"] in (r["title"] or "") and epoch(r["at"]) >= t0]
    if not mine or any(r["status"] != "completed" for r in mine):
        if time.time() - epoch(it["verifyAt"]) > 4 * 3600:
            it.update(stage="done", verified=False, reason="انتهت مهلةُ القياس الجديد — الترقيةُ تمّت ولم يُتحقَّق")
            log(it, it["reason"])
        return
    import heard_gate as H
    idx, live_sha = ops.live(it["key"])
    rep = ops.state_report(it["key"])
    if rep.get("sha256") != live_sha:
        log(it, "تقريرُ السماع على بصمةٍ غيرِ الحيّ الجديد — يُنتظر")
        it["verifyTries"] = it.get("verifyTries", 0) + 1
        if it["verifyTries"] > 6:
            it.update(stage="done", verified=False, reason="قياسٌ جديدٌ لم يصل إلى الدلو على بصمة الحيّ")
        return
    maps = {int(k): v for k, v in (rep.get("maps") or {}).items()}
    cs = H.by_surah(idx["entries"])
    residual = {}
    for s in it["fixedSurahs"]:
        m = maps.get(s)
        if not m:
            residual[str(s)] = "بلا خريطة"
            continue
        rows = H.surah_rows({a: v[0] for a, v in cs[s].items()}, m)
        dev = [r for r in rows if r["status"] == "dev"]
        if dev:
            residual[str(s)] = f"{len(dev)} آيةً منحرفة (أقصاها {max(abs(r['devMs']) for r in dev) / 1000:.1f}ث)"
    it.update(stage="done", verified=not residual, residual=residual, newSha8=live_sha[:8], runRef=rep.get("run"))
    log(it, "تحقّق: لا انحرافَ في السور المرقّاة بقياسٍ جديد" if not residual else f"بقايا بعد القياس الجديد: {residual}")


# ───────────────────────────── شاهدُ Whisper للمتبقّي (‏2026-12-14) ─────────────────────────────
# ما ردّه pin_heard لآيةٍ ضعيفةِ المرساة (‏استُثنيت فبقيت تاليتُها منحرفةً أو غيرَ صاعدة) كان يقف «مُخفقاً» نهائياً
# (‏24 فهرساً في 2026-12-14). المسارُ المبنيُّ لذلك في pin_heard هو `--witness-run` (‏شاهدُ Whisper float32 على نافذة
# الآية)، ولم يكن المحرّكُ يطلقه. هذه المرحلةُ تطلقه مرّةً واحدةً لكلّ عنصر على الآيات المسمّاة وسابقاتها، ثمّ يُخطَّط
# من جديد بها. ⛔ لا حارسَ يُرخى ولا عتبة: الشاهدُ يُقبل أو يُردّ داخل pin_heard بشروطه كما هي، وبعده البوّاباتُ كلُّها.
def witness_targets(it):
    """{سورة: [آيات]} تحتاج شاهداً: المستثناةُ لضعف مرساتها، والباقيةُ منحرفةً بعد التثبيت — وجارتاها.

    ‏2026-12-14: الجارةُ التالية أيضاً، لأنّ مرساةَ المنحرفة كثيراً ما تتخطّى بدءَ تاليتها غيرِ المقيسة فتُسقَط من
    الخطّة (‏habdan 76:11 · nathier 20:18 · zahrani 29:58)؛ والآيةُ التي لا وجود لها لا نافذةَ لها فتُترك."""
    out = {}
    for s, ayahs in (it.get("skipPins") or {}).items():
        for a in ayahs:
            out.setdefault(str(s), set()).update({int(a) - 1, int(a), int(a) + 1})
    for s, v in (it.get("surahResults") or {}).items():
        if not str(v).startswith("failed"):
            continue
        m = AYAHS_RE.search(str(v))
        for a in (int(x) for x in (m.group(1).split(",") if m else ()) if x):
            out.setdefault(str(s), set()).update({a - 1, a, a + 1})
    return {s: sorted(a for a in v if a >= 1) for s, v in sorted(out.items(), key=lambda kv: int(kv[0])) if v}


def to_witness(it):
    """إخفاقُ تثبيتٍ بآياتٍ مسمّاة ⇒ مرحلةُ الشاهد، ما دامت فيها آيةٌ لم يُشهد لها وعددُ الجولات < WITNESS_MAX_ROUNDS.
    يُرجع True إن حُوّل."""
    rounds = int(it.get("witnessRounds") or (1 if it.get("witnessTried") else 0))
    if rounds >= WITNESS_MAX_ROUNDS:
        return False
    prev = {str(k): set(v) for k, v in (it.get("witnessAyahs") or {}).items()} if it.get("witnessRuns") else {}
    tg = witness_targets(it)
    if not tg or not any(set(v) - prev.get(s, set()) for s, v in tg.items()):
        return False
    for s, v in prev.items():
        tg[s] = sorted(set(tg.get(s, ())) | v)
    tg = dict(sorted(tg.items(), key=lambda kv: int(kv[0])))
    it.update(stage="witness_launch", witnessAyahs=tg, witnessTried=True, witnessRounds=rounds + 1)
    it.pop("witnessRuns", None)
    log(it, f"يُطلَب شاهدُ Whisper للآيات {tg} قبل الحكم بالإخفاق")
    return True


def revive_witness(st):
    """ما أخفق بردّ pin_heard قبل وجود مرحلة الشاهد يُعاد إليها مرّةً واحدة."""
    for it in st["items"].values():
        if it.get("stage") != "failed":
            continue
        if not str(it.get("reason", "")).startswith("كلُّ السور ردّها pin_heard"):
            continue
        counted = it.get("_counted")
        if to_witness(it):
            if counted:
                it.pop("_counted", None)
                st["stats"]["failedSurahs"] -= len(it.get("surahs") or [])
            it["noStreak"] = True


def witness_windows(entries_s, cmap, ayahs, total_ms=None):
    """نوافذُ «آية:بدء-نهاية» تضمّ البدءَ المنشورَ ومرساةَ الخريطة (‏±WITNESS_PAD_MS)؛ وإن تباعدا جدّاً فنافذةُ المرساة وحدها."""
    wins = []
    anc = cmap.get("anchors") or {}
    for a in ayahs:
        e = entries_s.get(a)
        rec = anc.get(str(a))
        am = rec[0] if isinstance(rec, list) and rec and rec[0] else None
        if not e and not am:
            continue
        pub = [int(e[0]), int(e[1] if e and e[1] is not None else e[0])] if e else None
        cands = []
        if am and pub:
            cands.append((min(pub[0], am[0]), max(pub[1], am[1])))
        cands.append(tuple(am[:2]) if am else tuple(pub))
        win = None
        for lo, hi in cands:                                        # الأوسعُ أوّلاً، بحشوٍ ثمّ بلا حشو، ضمن 120ث
            for pad in (WITNESS_PAD_MS, 0):
                l2, h2 = max(0, int(lo) - pad), int(hi) + pad
                if total_ms:
                    h2 = min(h2, int(total_ms))
                if 0 < h2 - l2 <= WITNESS_MAX_SPAN_MS:
                    win = (l2, h2)
                    break
            if win:
                break
        if win:
            wins.append(f"{a}:{win[0]}-{win[1]}")
    return wins


def witness_launch(ops, it):
    import heard_gate as H
    if ops.fleet_count() >= FLEET_MAX:
        log(it, f"الأسطول ≥ {FLEET_MAX}: لا إطلاقَ للشاهد في هذه الجولة")
        return
    idx, _ = ops.live(it["key"])
    maps = (ops.state_report(it["key"]).get("maps") or {})
    cs = H.by_surah(idx["entries"])
    riw = it["key"].split("/")[1]
    sent = dict(it.get("witnessSent") or {})
    stamp = it.get("witnessStamp") or now_iso().replace(":", "").replace("-", "")
    it["witnessStamp"] = stamp
    for s, ayahs in (it.get("witnessAyahs") or {}).items():
        if s in sent:
            continue
        m = maps.get(str(s)) or {}
        if not m.get("fileRef"):
            continue
        wins = witness_windows(cs.get(int(s), {}), m, ayahs, m.get("totalMs"))
        if not wins:
            continue
        tag = f"heard-engine {it['key']} {stamp}"
        ok, err = ops.dispatch(WITNESS_WF, url=m["fileRef"], surah=str(s), ayahs=",".join(wins), riwaya=riw,
                               model="small", reason=tag)
        if not ok:
            it["witnessSent"] = sent
            log(it, f"تعذّر إطلاقُ الشاهد س{s}: {err}")
            return
        sent[s] = tag
    if not sent:
        it.update(stage="failed", reason=it.get("reason", "") + " · ولا نافذةَ لشاهد Whisper")
        return
    it.update(stage="witnessing", witnessSent=sent, witnessAt=now_iso())
    log(it, f"أُطلق شاهدُ Whisper للسور {sorted(sent, key=int)}")


def witnessing(ops, it):
    t0 = epoch(it["witnessAt"]) - 120
    runs = ops.runs(WITNESS_WF)
    got, pending = {}, False
    for s, tag in it["witnessSent"].items():
        mine = [r for r in runs if str(r.get("title") or "").endswith(tag) and epoch(r["at"]) >= t0
                and f"س{s} " in str(r.get("title") or "")]
        ok = [r for r in mine if r["status"] == "completed" and r["conclusion"] == "success"]
        if ok:
            got[s] = str(ok[0]["id"])
        elif not mine or any(r["status"] != "completed" for r in mine):
            pending = True
    if pending and time.time() - epoch(it["witnessAt"]) <= WITNESS_TIMEOUT_S:
        return
    if not got:
        it.update(stage="failed", reason=it.get("reason", "") + " · ولم ينجح شاهدُ Whisper")
        log(it, "لم ينجح شاهدُ Whisper — يبقى الإخفاق")
        return
    it["witnessRuns"] = got
    for f in ("cand", "candSha8", "candAt", "checks", "gatesAt", "gatesSent", "diagAt", "diagWaits", "witnessSent",
              "witnessAt", "witnessStamp"):
        it.pop(f, None)
    it["stage"] = "queued"
    log(it, f"وصل شاهدُ Whisper {got} — يُخطَّط من جديد بالآيات المشهودة")


STAGES = {"witness_launch": witness_launch, "witnessing": witnessing, "struct": struct_item, "gate_launch": gate_launch, "gating": gating, "promote_check": promote_check,
          "promoting": promoting, "verify_launch": verify_launch, "verifying": verifying}


def finish_stats(st, it):
    # ⭐ 2026-12-11: الترقيةُ نجاحٌ ساعةَ وقوعها لا بعد التحقّق — وإلا أوقفت ردودٌ مشروعةٌ متفرّقةٌ المحرّكَ
    #    وثماني ترقياتٍ تنتظر التحقّق (‏وقعت 03:00Z). ومرّةً واحدةً للعنصر، فلا تُخفي نبضاتُ التحقّق إخفاقاتٍ تالية.
    if it.get("promotedAt") and not it.get("_promoCounted"):
        it["_promoCounted"] = True
        st["failStreak"] = 0
    if it["stage"] == "done" and it.get("promotedAt"):
        st["failStreak"] = 0
        st["stats"]["promotedIndexes"] += 1
        st["stats"]["fixedSurahs"] += len(it.get("fixedSurahs") or [])
        st["stats"]["failedSurahs"] += it.get("pendingFailed", 0)
    elif it["stage"] == "failed" and not it.get("_counted"):
        it["_counted"] = True
        if not it.pop("noStreak", None):
            st["failStreak"] += 1
        st["stats"]["failedSurahs"] += len(it.get("surahs") or [])


STALE_DIAG_RC0 = "تعذّرت الترقية: ⛔ لم يُرقَّ (rc=0)"


def revive_stale_diag(st):
    """مرّةً واحدة لكلّ عنصر: ما رُدّ بـrc=0 قبل إصلاح 2026-12-10 كان تشخيصاً قديماً لا حكماً، فيُعاد إلى الترقية."""
    for it in st["items"].values():
        if it.get("stage") == "failed" and STALE_DIAG_RC0 in (it.get("reason") or "") and "diagWaits" not in it:
            if it.pop("_counted", None):
                st["stats"]["failedSurahs"] -= len(it.get("surahs") or [])
            it.pop("reason", None)
            it.pop("diagAt", None)
            it.update(stage="promoting", diagWaits=0)
            log(it, "أُعيد إلى الترقية: ردُّ rc=0 كان تشخيصَ كتالوجٍ قديماً — يُجدَّد التشخيص وتُعاد المحاولة")


ASC_REFUSAL = "حدودٌ غيرُ صاعدة"


def revive_ascending(st):
    """مرّةً واحدة لكلّ عنصر: ما ردّه pin_heard بـ«حدودٌ غيرُ صاعدة» قبل إصلاح plan_surah (‏2026-12-10، المرساةُ المتعارضة
    تُسقَط وحدَها) يُعاد إلى الطابور فيُخطَّط من جديد بالخطّة المصحَّحة. وحارسُ الصعود في pin_heard كما هو حرفاً.
    ⭐ وإخفاقُه الثاني يُحسب في الإحصاء لا في عدّاد التوقّف: هو إعادةُ ما رُدّ أصلاً، فلا يوقف المحرّكَ تتابعُ ردودٍ قديمة."""
    for it in st["items"].values():
        if it.get("stage") == "failed" and ASC_REFUSAL in (it.get("reason") or "") and "ascRevived" not in it:
            if it.pop("_counted", None):
                st["stats"]["failedSurahs"] -= len(it.get("surahs") or [])
            it["prevReason"] = (it.pop("reason", "") or "")[:300]
            it.update(stage="queued", ascRevived=True, noStreak=True)
            log(it, "أُعيد إلى الطابور: ردُّ «حدودٌ غيرُ صاعدة» سبق إصلاحَ الخطّة — يُخطَّط من جديد")


def tick(ops, st, only=None):
    if st.get("paused") or st.get("halted"):
        print("⏸️ المحرّك موقوف:", st.get("halted") or "paused")
        return st
    if (not only and (not st.get("plannedAt") or time.time() - epoch(st["plannedAt"]) > REPLAN_S
                      or not any(i["stage"] == "queued" for i in st["items"].values())
                      and not any(i["stage"] not in ("done", "failed") for i in st["items"].values()))):
        merge_plan(st, scan_live(ops))
    items = st["items"]
    revive_stale_diag(st)
    revive_ascending(st)
    revive_weak(st)
    revive_approved_holds(st)
    revive_witness(st)
    # مفتاحٌ صريحٌ وُسم منتهياً زوراً (‏لم يُجرَّ ولم يُرقَّ) يُعاد إلى الطابور بلا انتظار إعادة تخطيط
    o = items.get(only) if only else None
    if o and o["stage"] == "done" and not o.get("attempts") and not o.get("promotedAt"):
        o["stage"] = "queued"
        log(o, "أُعيد إلى الطابور: وُسم منتهياً زوراً قبل أن يُجرَّ")
    active = [i for i in items.values() if i["stage"] not in ("queued", "done", "failed")]
    # شاهدُ Whisper لا يشغل مقعداً من MAX_ACTIVE (‏قارئٌ رخيص · حارسُ الأسطول يكفيه)
    for it in active:
        try:
            STAGES[it["stage"]](ops, it)
        except Exception as ex:                                     # noqa: BLE001
            it["errs"] = it.get("errs", 0) + 1
            log(it, f"استثناءٌ في {it['stage']}: {type(ex).__name__}: {str(ex)[:200]}")
            if it["errs"] >= 5:
                it.update(stage="failed", reason=f"أخفقت المرحلة {it['stage']} خمساً: {str(ex)[:200]}")
        finish_stats(st, it)
    if st["failStreak"] >= MAX_FAILS:
        st["halted"] = f"{MAX_FAILS} إخفاقاتٍ متتالية بلا نجاح — راجِع events قبل الاستئناف ({now_iso()})"
        return st
    n_active = sum(1 for i in items.values() if i["stage"] not in ("queued", "done", "failed") + WITNESS_STAGES)
    scope = st.get("scope")           # قائمةُ مفاتيح مأذونة (‏تجريبٌ محكوم) أو None = الطابورُ كلُّه
    queue = sorted((i for i in items.values() if i["stage"] == "queued" and (i["key"] == only if only else ((not scope or i["key"] in scope) and riwaya_ok(st, i["key"])))),
                   key=lambda i: (-i["worstMs"], -i["totalDev"]))
    if queue and n_active < MAX_ACTIVE and ops.fleet_count() < FLEET_MAX:
        for it in queue[:MAX_ACTIVE - n_active]:
            it["attempts"] = it.get("attempts", 0) + 1
            it["stage"] = "pinning"
            try:
                pin_item(ops, it)
            except Exception as ex:                                 # noqa: BLE001
                it.update(stage="failed", reason=f"تعذّر التثبيت: {type(ex).__name__}: {str(ex)[:300]}")
                log(it, it["reason"])
            finish_stats(st, it)
    return st


def main(argv=None):
    argv = argv or sys.argv[1:]
    cmd = argv[0] if argv else "status"
    st = load_state()
    ops = Ops()
    if cmd == "plan":
        merge_plan(st, scan_live(ops))
    elif cmd == "tick":
        only = argv[1] if len(argv) > 1 and argv[1] else None
        if only and only not in st["items"]:
            merge_plan(st, scan_live(ops))
        st = tick(ops, st, only)
    elif cmd == "scope":          # scope none | scope key1,key2  (‏وَ riwayat:hafs,qalun)
        arg = argv[1] if len(argv) > 1 else "none"
        if arg.startswith("riwayat:"):
            st["riwayat"] = [x for x in arg[8:].split(",") if x] or None
        else:
            st["scope"] = None if arg == "none" else [x for x in arg.split(",") if x]
    elif cmd == "probe":          # probe <مفتاح>@<سورة>@<من>-<إلى> — تشخيصٌ للقراءة فقط، لا يحفظ الحالة
        import heard_gate as H
        from drop_surah import SURAH_AYAHS
        key, sur, rng = argv[1].split("@")
        lo, hi = (int(x) for x in rng.split("-"))
        idx, _ = ops.live(key)
        m = (ops.state_report(key).get("maps") or {})[sur]
        cs = H.by_surah(idx["entries"]).get(int(sur), {})
        rows = H.surah_rows({a: v[0] for a, v in cs.items()}, m)
        for r in rows:
            if lo <= r["ayah"] <= hi:
                e = cs.get(r["ayah"])
                print(json.dumps({"r": r, "pub": [e[0], e[1]] if e else None,
                                  "anchor": (m.get("anchors") or {}).get(str(r["ayah"]))}, ensure_ascii=False))
        it = st["items"].get(key) or {}
        pl = plan_surah({a: v[0] for a, v in cs.items()}, m, SURAH_AYAHS[int(sur) - 1],
                        skip=[int(a) for a in (it.get("skipPins") or {}).get(sur, ())],
                        wit_ayahs=[int(a) for a in (it.get("witnessAyahs") or {}).get(sur, ())])
        print("الخطّة:", json.dumps(pl, ensure_ascii=False))
        return 0
    elif cmd == "unhalt":
        st["halted"] = None
        st["failStreak"] = 0
    elif cmd != "status":
        print(__doc__)
        return 2
    save_state(st)
    c = {}
    for i in st["items"].values():
        c[i["stage"]] = c.get(i["stage"], 0) + 1
    print("الحالة:", json.dumps(c, ensure_ascii=False), "| الإحصاء:", json.dumps(st["stats"], ensure_ascii=False),
          "| موقوف:", st.get("halted"))
    for i in sorted(st["items"].values(), key=lambda i: -i["worstMs"])[:15]:
        print(f"  {i['stage']:14s} {i['key']} أسوأ {i['worstMs'] / 1000:.0f}ث سور {i['surahs']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
