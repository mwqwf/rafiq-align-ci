#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يُسقط سورةً من فهرس توقيتات ويكتب نسخةً جديدة إلى الاختبار — بأثرٍ موثَّق.

    python tools/index_qa/drop_surah.py --key timings/qalun/akri_qalun.jz \\
        --sha 0cfa027e... --surah 24 --reason "بترٌ مصدري: نسبة المدة 0.39"

**لماذا يوجد هذا التحويل؟** لأنّ **توقيتاً تامَّ الظاهر على صوتٍ ناقص لا
يُشحن** (قرار المشرف github-f4): سورةُ الفرقان في `husary_douri` وسورة النور
في `akri_qalun` مفهرستان كاملتين على ملفّين ينقصهما ثلث الصوت وأكثر، فيسمع
الحافظ آيةً ويقرأ غيرها **بلا خطأ ظاهر**. والعلاج ليس إعادة فهرسة (ستُنتج
توقيتاً «ناجحاً» على البتر نفسه) بل **إسقاط السورة حتى يُصلح مصدرها**.

## ما يفعله بالضبط

1. يقرأ الفهرس من الدلو ويتحقّق أنّ بصمته **هي المطلوبة** — فلا يُحوَّل شيءٌ
   لا نعرف عينه.
2. يحذف **كل** مداخل السورة، ويسجّلها في `missing` بسبب **`source_truncated`**
   مع معرّفاتها وعددها — فالغياب **يُعلن بسببه** ولا يُبتلع في العدّ.
3. يكتب في الترويسة أثرَ التحويل: `transform` بالبصمة **الأصلية** والسورة
   والسبب والزمن — فمن يقرأ النسخة الجديدة يعرف **من أين جاءت ولماذا**.
4. يرفعها إلى `timings-staging/{riwaya}/{reciter}.{بصمةٌ جديدة}.jz` —
   **ولا يمسّ الأصل بحال**، فالاستبدال لا يقع إلا بترقيةٍ من البوابة بحكم.

⛔ **ولا يعيد حساب ما لم يُعد قياسه:** `refineStats` و`medTargeted` و`vad`
تبقى كما هي لأنها تصف **البناء** لا المجموعة المشحونة، ويقول ذلك `transform`
صراحةً. أمّا ما يتغيّر بالحذف حقاً (‏`entries` و`lowCount` و`missing`) فيُعاد
حسابه من المداخل الباقية.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                 # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import promote                                                       # noqa: E402

AYAHS = 6236
# خرائطُ «سورة ⇒ سجلّ» في الترويسة: تُحذف منها السورةُ المُسقطة (‏انظر main).
_SURAH_MAPS = ("engineBySurah", "sourceBySurah", "sourceTimingBySurah",
               "alignmentModelBySurah", "dualFixEvidenceBySurah")


def pruned_surah_maps(idx, surahs):
    """خرائطُ السور في الترويسة بعد حذف السور المُسقطة — ما تغيّر منها فقط."""
    gone = {str(n) for n in surahs}
    out = {}
    for field in _SURAH_MAPS:
        m = idx.get(field)
        if isinstance(m, dict) and gone & {str(k) for k in m}:
            out[field] = {k: v for k, v in m.items() if str(k) not in gone}
    return out


# ⭐ (‏طلب توريث drop_ayahs · 2026-11-10) دوالُّ الإعلان نُقلت حرفاً إلى الوحدة المشتركة `declarations.py`
#    ليستعملها drop_surah وpin_heard وdrop_ayahs بنسخةٍ واحدة؛ والأسماءُ القديمة باقيةٌ هنا لمن يستوردها.
from declarations import DECL_FIELDS as _DECL_FIELDS                    # noqa: E402,F401
from declarations import merged_op, prior_declarations                  # noqa: E402,F401
from declarations import op_surahs as _op_surahs                        # noqa: E402,F401
from declarations import declared_absent                                # noqa: E402


def carried_declared_tails(idx, kept, surahs, reason_code, reason_user, prior=None):
    """إعلاناتُ «الذيل المبتور» في الأصل التي تبقى صحيحةً بعد **إسقاط** سورٍ أخرى (fixV · 2026-10-05).

    ⛔ العطبُ المقيس (‏akri_qalun.4a48d8c3): إسقاطُ سورةٍ يكتب ترويسةً جديدة فيمحو
    `transform.truncatedTail` و`declare_gap:س` لسورةٍ أخرى أُعلن ذيلُها بقاعدة المالك ⇒ يعود
    حارسُ البتر في الترقية فيردّها، ولا طريقَ لإسقاط سورةٍ وإبقاء إعلان أخرى معاً.
    ⇒ يُحمل الإعلانُ **كما هو** بشروطٍ مجتمعة، وإلا رُدّ الإسقاطُ كلُّه (‏لا يُمحى صامتاً):
      ① الأصلُ أعلنه (`declare_gap:س` في `op`) وسورتُه ليست من المُسقَطة الآن.
      ② مداخلُها الباقية هي البادئةُ 1..N المسمّاة لا غير.
      ③ الإسقاطُ الجديد بـ`SOURCE_TRUNCATED` و`reasonUser` (‏شرطا التطبيق لعرض سبب النقص).
    يُرجع ({س: سجلّ}, [س…]) — والسجلُّ لا يُعدَّل بحرف."""
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    tails = (tr or {}).get("truncatedTail") or {}
    declared = set()
    for m in re.findall(r"declare_gap:([\d,\s]+)", str((tr or {}).get("op") or "")):
        declared |= {int(x) for x in re.findall(r"\d+", m)}
    # ⭐ (2026-11-15 · akri_qalun.d5aa0d41←e243c200) أداةٌ تكتب `op` جديداً (‏ctc_splice) وتحفظ السابقَ في `priorOp`
    #    فيصير إعلانُ الذيل في `priorOp` وحده، فكان يُمحى صامتاً. ⇒ يُقرأ `priorOp` أيضاً، لكنّ ما عُرف منه
    #    وحده لا يُحمل إلا بسجلٍّ سويٍّ في `declarations[س]` (‏declare_gap + SOURCE_TRUNCATED + reasonUser)
    #    مهما كان رمزُ الإسقاط الجديد — فلا يُحمل ذيلٌ بلا سجلِّه، ولا يُرخى شرطٌ ممّا سبق.
    via_prior = set()
    for m in re.findall(r"declare_gap:([\d,\s]+)", str((tr or {}).get("priorOp") or "")):
        via_prior |= {int(x) for x in re.findall(r"\d+", m)}
    via_prior -= declared
    declared |= via_prior
    decl_all = (tr or {}).get("declarations") if isinstance((tr or {}).get("declarations"), dict) else {}
    out, names = {}, []
    for s, rec in tails.items():
        if int(s) in surahs:
            continue
        if int(s) not in declared or not isinstance(rec, dict):
            continue
        have = sorted(int(e["ayahId"].split(":")[1]) for e in kept
                      if e["ayahId"].startswith(f"{s}:"))
        if have != list(range(1, int(rec.get("published") or 0) + 1)):
            raise SystemExit(f"⛔ س{s}: إعلانُ الذيل المبتور الموروث لا يطابق مداخلَها — لا يُحمل كذب")
        if int(s) in via_prior:
            d = decl_all.get(str(s)) or {}
            if (d.get("op") != "declare_gap" or d.get("reasonCode") != "SOURCE_TRUNCATED"
                    or not str(d.get("reasonUser") or "").strip()):
                raise SystemExit(f"⛔ س{s}: إعلانُ الذيل في priorOp وحده بلا سجلٍّ سويٍّ في declarations "
                                 f"(declare_gap + SOURCE_TRUNCATED + reasonUser): {d}")
        if prior is not None:
            # ⭐ إعلانُ الذيل يُحمل **بسجلّه هو** (‏`declarations[س]`): رمزُه SOURCE_TRUNCATED ونصُّه كما
            #    كُتبا، فلا يُشترط أن يحمل الإسقاطُ الجديدُ الرمزَ نفسَه — ولا يُقبل سجلٌّ ينقصه أحدُهما.
            d = prior.get(str(s)) or {}
            if (d.get("op") != "declare_gap" or d.get("reasonCode") != "SOURCE_TRUNCATED"
                    or not str(d.get("reasonUser") or "").strip()):
                raise SystemExit(f"⛔ س{s}: إعلانُ الذيل الموروث بلا سجلٍّ سويّ (declare_gap + SOURCE_TRUNCATED "
                                 f"+ reasonUser): {d}")
        elif reason_code != "SOURCE_TRUNCATED" or not (reason_user or "").strip():
            raise SystemExit(f"⛔ الأصلُ يُعلن ذيلَ س{s} مبتوراً، والإسقاطُ الجديد بلا SOURCE_TRUNCATED "
                             f"و--reason-user ⇒ يمحو الإعلانَ عن المستخدم. اذكرهما.")
        out[str(s)] = rec
        names.append(int(s))
    return out, sorted(names)


# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
# ⭐ وضعُ `--reaffirm`: إعادةُ كتابةِ إعلاناتٍ **قائمةٍ** حرفاً، بلا مسّ مدخلٍ ولا إضافةِ إعلانٍ ولا حذفِه (‏2026-11-13).
#
# العلّةُ المقيسة (‏akri_qalun.5ab97519): الحيُّ ناتجُ `graft_surahs` فـ`op` فيه `graft_surahs:…` والإعلاناتُ موروثةٌ في
# `declarations`/`dropSurah`/`priorOp`؛ و`promote.inherited_drops` لا يورّث حجبَ OTHER إلا عن أصلٍ يبدأ `op` فيه بـ`drop_surah:`
# ⇒ كلُّ مرشّحٍ فوقه يُردّ. و`main` يرفض إعادةَ إعلانِ سورةٍ معلَنة (‏`_again`) — وهو حقٌّ لا يُرخى.
# ⇒ هذا وضعٌ مستقلٌّ صريح: لا يُعلن شيئاً جديداً، إنما يكتب `op` صادقاً (‏`merged_op`) عن الإعلانات نفسِها حرفاً،
#   ويُلزم دليلَ الحجب الأصليّ نفسَه. ولا يمسّ `promote.py` ولا حارساً آخر.
# وكلُّ شرطٍ موسومٌ بـ`[reaffirm:<اسم>]` في رسالته، وباختبارٍ يُثبت أنّ إزالتَه تكسره (‏test_drop_surah_reaffirm.py).
# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
REPO = HERE.parent.parent
EVIDENCE_DIR = "ops/evidence"


def _reject(tag, msg):
    raise SystemExit(f"⛔ [reaffirm:{tag}] {msg}")


def _sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reaffirm_evidence(evidence, key, surahs, prior, repo=None):
    """يتحقّق أنّ `evidence` هو ملفُّ الدليل الذي استند إليه حجبُ كلّ سورةٍ مسمّاة، ويُرجع سجلَّه للترويسة.

    الشروطُ مجتمعة: ملفٌّ موجودٌ داخل المستودع تحت `ops/evidence/` · قاموسُ JSON مفتاحُه `key` نفسُه (‏القارئُ والرواية) ·
    `liveSha256` بصمةٌ كاملة · يسمّي كلَّ سورةٍ مسمّاة في `surahs` وفي `cases` بآيةٍ منها وبشاهدٍ ذي `runId`.
    والربطُ الآليّ: كلُّ `runId` لشهود السورة مذكورٌ بنصّه في `reason` سجلِّها ⇒ `link="reason-runId"`؛ وإن لم يُذكر
    (‏سجلٌّ مشتقٌّ من حقولٍ عليا لا تسمّي الشاهد) ⇒ `link="path"`: يُقبل لأنّ المسارَ وبصمتَه يُسجَّلان في الترويسة
    والملفَّ في المستودع — ويُعلَن ذلك في المخرَج لا يُخفى."""
    repo = Path(repo or REPO).resolve()
    if not evidence:
        _reject("no_evidence", "--reaffirm يلزمه --evidence <ملفّ الدليل الذي استند إليه الحجبُ الأصليّ>")
    p = Path(evidence)
    p = (p if p.is_absolute() else repo / p).resolve()
    try:
        rel = p.relative_to(repo)
    except ValueError:
        rel = None
    if rel is None or not str(rel).replace("\\", "/").startswith(EVIDENCE_DIR + "/"):
        _reject("evidence_outside", f"الدليل {evidence} ليس داخل المستودع تحت {EVIDENCE_DIR}/")
    if not p.is_file():
        _reject("evidence_file", f"ملفّ الدليل غير موجود: {rel}")
    try:
        ev = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        _reject("evidence_file", f"ملفّ الدليل لا يُقرأ JSON: {e}")
    if not isinstance(ev, dict) or ev.get("key") != key:
        _reject("evidence_key", f"الدليلُ لفهرسٍ آخر ({(ev or {}).get('key') if isinstance(ev, dict) else type(ev).__name__!r}) "
                                f"لا {key}")
    if not re.fullmatch(r"[0-9a-f]{64}", str(ev.get("liveSha256") or "")):
        _reject("evidence_key", "الدليلُ بلا liveSha256 كاملة — لا يُعرف على أيّ فهرسٍ قِيس")
    ev_surahs = {int(s) for s in (ev.get("surahs") or []) if str(s).isdigit()}
    cases = ev.get("cases") if isinstance(ev.get("cases"), dict) else {}
    links = {}
    for s in surahs:
        case = cases.get(str(s))
        if s not in ev_surahs or not isinstance(case, dict) or not str(case.get("ayah") or "").startswith(f"{s}:"):
            _reject("evidence_surah", f"س{s} ليست في الدليل {rel} (‏surahs وcases بآيةٍ منها)")
        runs = [w.get("runId") for w in (case.get("witnesses") or []) if isinstance(w, dict) and w.get("runId")]
        if not runs or any(type(r) is not int for r in runs):
            _reject("evidence_surah", f"س{s}: الدليلُ بلا شاهدٍ ذي runId صحيح")
        reason = str(prior[str(s)].get("reason") or "")
        links[str(s)] = ("reason-runId" if all(re.search(rf"(?<!\d){r}(?!\d)", reason) for r in runs)
                         else "path")
    return {"path": str(rel).replace("\\", "/"), "sha256": _sha_file(p),
            "liveSha256": ev["liveSha256"], "link": links}


def reaffirm(idx, live_sha, key, surahs, evidence, *, reason=None, reason_code=None, reason_user=None, repo=None):
    """يُرجع فهرساً **مداخلُه ووسمُ اكتماله وسائرُ ترويسته** هي الأصلُ حرفاً، و`transform` فيه يعيد كتابة الإعلانات القائمة
    بـ`op = merged_op(...)` صادقاً. ويردّ (‏`SystemExit` موسوماً) عند أيّ شرطٍ لا يتحقّق — انظر رأسَ القسم."""
    want = f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz"
    if key != want or not re.fullmatch(r"[0-9a-f]{64}", str(live_sha or "")):
        _reject("key_live", f"--reaffirm للحيّ المنشور وحده ({want}) ببصمةٍ كاملة، لا {key}")
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else None
    if not tr:
        _reject("not_declared", "الأصلُ بلا transform — لا إعلانَ قائماً يُعاد تأكيده")
    if str(tr.get("op") or "").startswith("drop_surah:"):
        _reject("op_already", f"op الأصل يبدأ بـdrop_surah: سلفاً ({tr.get('op')}) — لا شيءَ يُعاد تأكيده")
    if not surahs or len(set(surahs)) != len(surahs) or any(not 1 <= s <= 114 for s in surahs):
        _reject("not_declared", f"قائمةُ السور غير سويّة: {surahs}")
    prior = prior_declarations(idx)
    named_in = ({str(k) for k in (tr.get("declarations") or {})}
                | {str(s) for s in (tr.get("dropSurah") or [])}
                | {str(s) for s in _op_surahs(tr.get("priorOp"), "drop_surah")}
                | {str(s) for s in _op_surahs(tr.get("priorOp"), "declare_gap")})
    present = {int(e["ayahId"].split(":")[0]) for e in idx.get("entries") or []}
    for s in surahs:
        if str(s) not in named_in or str(s) not in prior:
            _reject("not_declared", f"س{s} غيرُ معلَنةٍ في الأصل (‏declarations · dropSurah · priorOp) — "
                                    f"--reaffirm لا يُعلن جديداً")
        if prior[str(s)].get("op") != "drop_surah":
            _reject("not_drop", f"س{s} إعلانُها {prior[str(s)].get('op')} لا drop_surah — لا يُعاد تأكيده إسقاطاً")
        if s in present:
            _reject("has_entries", f"س{s} لها مداخلُ في الأصل — الإعلانُ القائم لا يصفها")
    # ⛔ الحقولُ الثلاثةُ تحمل الإعلاناتِ نفسَها: `dropSurah` = سورُ سجلّات drop_surah، و`priorOp` (‏إن وُجد) = `merged_op`.
    drops = {int(k) for k, d in prior.items() if d.get("op") == "drop_surah"}
    if {int(s) for s in (tr.get("dropSurah") or [])} != drops:
        _reject("fields_disagree", f"dropSurah {tr.get('dropSurah')} ≠ سورِ سجلّات drop_surah {sorted(drops)}")
    if tr.get("priorOp") is not None and tr.get("priorOp") != merged_op(prior):
        _reject("fields_disagree", f"priorOp {tr.get('priorOp')!r} ≠ ما تقوله السجلّات {merged_op(prior)!r}")
    if drops & present:
        _reject("has_entries", f"سجلّاتُ drop_surah تسمّي سوراً لها مداخل: {sorted(drops & present)}")
    for name, val, fld in (("--reason-code", reason_code, "reasonCode"), ("--reason-user", reason_user, "reasonUser"),
                           ("--reason", reason, "reason")):
        if val is None:
            continue
        bad = [s for s in surahs if prior[str(s)].get(fld) != val]
        if bad:
            _reject("arg_mismatch", f"{name} يخالف {fld} في سجلّ السور {bad} — --reaffirm يكتب السجلَّ القائم حرفاً")
    declared_absent(idx)                                    # حارسُ الوحدة المشتركة نفسُه: رمزٌ ونصٌّ ظاهران ولا مداخل
    ev = reaffirm_evidence(evidence, key, surahs, prior, repo=repo)

    from rename_reciter import entries_sha                                    # noqa: PLC0415
    esha = entries_sha(idx["entries"])
    out = dict(idx)
    keep = {k: v for k, v in tr.items()
            if k not in ("op", "fromSha256", "fromKey", "by", "at", "droppedEntries", "movedEntries",
                         "addedEntries", "removedEntries", "entriesSha256", "parentEntriesSha256", "declarations")}
    out["transform"] = {
        **keep,
        "declarations": {k: dict(v) for k, v in prior.items()},
        "op": merged_op(prior),
        "fromSha256": live_sha,
        "fromKey": key,
        "droppedEntries": 0, "movedEntries": 0, "addedEntries": 0, "removedEntries": 0,
        "entriesSha256": esha,
        "parentEntriesSha256": esha,
        "reaffirm": {"surahs": sorted(surahs), "replacedOp": tr.get("op"),
                     "replacedFrom": {k: tr.get(k) for k in ("fromKey", "fromSha256", "by") if tr.get(k) is not None},
                     "evidence": ev},
        "by": "drop_surah --reaffirm",
        "at": int(time.time() * 1000),
    }
    # ⛔ تحقّقٌ بعديّ على المخرَج نفسِه: لا يُرفع ما يخالف الوعد ولو أخطأ البناءُ أعلاه.
    if out["entries"] is not idx["entries"] or entries_sha(out["entries"]) != esha:
        _reject("post", "المداخلُ تبدّلت")
    if (tr.get("entriesSha256") and tr["entriesSha256"] != esha):
        _reject("post", f"entriesSha256 في الأصل {tr['entriesSha256'][:12]}… لا يطابق مداخلَه {esha[:12]}…")
    if {k: v for k, v in out.items() if k != "transform"} != {k: v for k, v in idx.items() if k != "transform"}:
        _reject("post", "حقلٌ خارج transform تبدّل")
    if prior_declarations(out) != prior or declared_absent(out) != declared_absent(idx):
        _reject("post", "الإعلاناتُ في المخرَج ليست هي القائمةَ حرفاً (‏إضافةٌ أو حذفٌ أو تبدّل)")
    for k in sorted(out["transform"].get("truncatedTail") or {}, key=int):
        ok, why = promote.declared_truncated_tail(out, k)
        if not ok:
            _reject("post", f"س{k}: إعلانُ الذيل لا يصحّ في المخرَج: {why}")
    for k in sorted(out["transform"].get("truncatedGaps") or {}, key=int):
        ok, why = promote.declared_truncated_gaps(out, k)
        if not ok:
            _reject("post", f"س{k}: الحجبُ الوسطيّ لا يصحّ في المخرَج: {why}")
    return out


# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
# ⭐ وضعُ `--reclassify-source-truncated`: تصحيحُ **رمزِ** إعلانِ سورةٍ محجوبةٍ كلِّها من `TIMING_UNDER_REPAIR` إلى
#    `SOURCE_TRUNCATED` حين يثبت بالقياس أنّ ملفَّ المصدر نفسَه ناقصٌ (‏2026-11-15 · benkirane_warsh.45e17a08 س13).
#
# العلّةُ المقيسة: شاهدا Whisper يسمعان في الملفّ نفسِه آيةً ثمّ، بعد ثوانٍ، آيةً بعد فجوةٍ كبيرةٍ من الآيات — أي أنّ الصوتَ
# المنشورَ يقفز فوق آياتٍ لا وجودَ لها فيه، فليست المشكلةُ في توقيتنا (‏يُصلَح بإعادة المحاذاة) بل في الملفّ (‏لا يُصلَح).
# ورمزُ «قيد الإصلاح» يَعِد بإصلاحٍ لن يأتي؛ والرمزُ الصادقُ بتر المصدر. وبابُ `drop_surah` يرفض إعلاناً جديداً لسورةٍ
# معلَنةٍ (‏`_again`) وهو حقٌّ لا يُرخى، و`--reaffirm` يكتب السجلَّ القائمَ حرفاً ولا يغيّر رمزَه ⇒ هذا وضعٌ ثالثٌ ضيّق.
#
# لا يُعلن جديداً ولا يحذف إعلاناً آخر ولا يمسّ مدخلاً: الناتجُ مطابقٌ للأصل بايتاً في المداخل وسائرِ الحقول، ويتغيّر
# فيه ما يلي وحدَه: سجلُّ السورة في `declarations` (‏الرمز والنصّان) · عدّادُ `missing.byReason` (‏تحويلُ عددِ آي السورة
# من `timing_under_repair` إلى `source_truncated`) · `transform` (‏المنشأ والأثر والرمزُ العلويّ حين يصفها وحدَها).
# وكلُّ شرطٍ موسومٌ بـ`[reclassify:<اسم>]` في رسالته، وباختبارٍ يُثبت أنّ إزالتَه تقبل ما كان يُرَدّ (‏test_drop_surah_reclassify.py).
# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
RECLASSIFY_FROM_CODE = "TIMING_UNDER_REPAIR"
RECLASSIFY_TO_CODE = "SOURCE_TRUNCATED"
RECLASSIFY_MIN_WITNESSES = 2
# أقصى ما يُقبل بين انتهاء مقطع الآية A-1 وبدء مقطع الآية B+1 في الشاهد نفسِه. لا يكفي أن تُسمع الآيتان؛ يلزم أن تتجاورا:
# الباقي من A-1 وأوّلُ B+1 غيرُ المسموعين لا يملآن أكثر من هذا، وإلا اتّسع بينهما ما يتّسع لآيةٍ من A..B لم يلتقطها النموذج.
RECLASSIFY_MAX_GAP_MS = 12000
_RUN_ID_RE = re.compile(r"[1-9]\d{5,14}")


def _reclass_reject(tag, msg):
    raise SystemExit(f"⛔ [reclassify:{tag}] {msg}")


def banned_terms_error(reason, reason_user):
    """نصُّ الردّ إن حمل `reason` أو `reason_user` أثرَ حوكمةٍ داخلية (‏الحقلان يُعرضان للمستخدم)، وإلا None."""
    for word in ("إذن المالك", "أمر المالك", "بإذنٍ نصّيّ", "بإذن نصي", "المشرف",
                 "D-186", "D-220", "D-098", "D-183", "github-", "المالك"):
        for field, name in ((reason or "", "--reason"), (reason_user or "", "--reason-user")):
            if word in field:
                return (f"⛔ {name} يحمل «{word}» — وهذا الحقلُ **يُعرض للمستخدم** "
                        f"في التطبيق. اكتب فيه ما يهمّ القارئَ (‏ما حدث ولماذا لا "
                        f"يجد الصوت)، وضع الإذنَ والقرارَ الإداريَّ في "
                        f"docs/qa/DROPPED_SURAHS.md.")
    return None


def parse_gap(text):
    m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", str(text or ""))
    if not m:
        _reclass_reject("gap_form", f"--gap يُكتب A-B (‏مثل 14-24) لا {text!r}")
    return int(m.group(1)), int(m.group(2))


def heard_gap_evidence(src, riwaya, surah, a, b, ref_words, run):
    """يتحقّق في شاهدٍ واحدٍ (‏سجلُّه من مصدره) أنّه يسمع، متتاليين متجاورين، W_K كلماتٍ من نصّ الآية A-1 ثمّ W_K كلماتٍ من نصّ
    الآية B+1، **وبينهما لا تُسمع W_K كلماتٍ متّصلةً من نصّ أيّ آيةٍ من A..B**. يُرجع تفصيلَ ما سُمع أو يردّ بوسمٍ.

    ⛔ لا يُشترط «لا كلمةَ» حرفيّاً: كلماتُ الوصل (‏في · من · الله · وهم) تتكرّر في كلّ الآيات فيستحيل. ولذا الوحدةُ هي مقطعُ W_K
    كلماتٍ متّصلةً (‏نفسُ عتبة البوّابة `pin_heard.W_K`)، ويُشترط في طرفَي الجوار ألّا يكون أيٌّ من مقطعَيهما من نصّ A..B،
    وأن تجتاز كلماتُهما `_span_ok` (‏الثقةُ وعدمُ الالتصاق بحدّ النافذة) — فلا يُصدَّق تفريغٌ ضعيفٌ.
    وطرفا الجوار يؤخذان من أيّ موضعٍ في نصّ الآيتين لا من مطلعهما وحدَه: فالنموذجُ يخطئ كثيراً في مطلع الآية (‏الرعد⇐الرعب)."""
    import heard_gate as HG                                           # noqa: PLC0415
    import pin_heard as PH                                            # noqa: PLC0415
    k = PH.W_K
    prev_w, next_w = ref_words(riwaya, surah, a - 1), ref_words(riwaya, surah, b + 1)
    if len(prev_w) < k or len(next_w) < k:
        _reclass_reject("heard_text", f"نصُّ {surah}:{a - 1} أو {surah}:{b + 1} أقصرُ من W_K={k}")
    grams = lambda w: {tuple(w[i:i + k]) for i in range(len(w) - k + 1)}      # noqa: E731
    prev_g, next_g = grams(prev_w), grams(next_w)
    gap_g = set()
    for ay in range(a, b + 1):
        gap_g |= grams(ref_words(riwaya, surah, ay))
    prev_g, next_g = prev_g - gap_g, next_g - gap_g          # مقطعٌ مشتركٌ مع A..B لا يُميّز موضعَه
    # ⭐ المقاطعُ تُجمع من كلّ نوافذ الشاهد؛ فنافذةُ الآية 13 تنتهي قبل نافذة الآية 25 أو تتداخل معها (‏في الشاهدين الحقيقيَّين:
    #    طرفُ 13:13 في نافذة 13 وطرفُ 13:25 في نافذة 25)، والترتيبُ والجوارُ يُقاسان بالزمن لا بموضع القائمة.
    recs = []
    for rec in (src.get("ayahs") or {}).values():
        win = rec.get("windowMs") or [None, None]
        tk = HG._wtoks(rec)
        recs.append((tk, win, [tuple(x[0] for x in tk[i:i + k]) for i in range(max(0, len(tk) - k + 1))]))
    prevs, nexts = [], []                                  # (بدء، نهاية، كلمات)
    for tk, win, words in recs:
        for i, w in enumerate(words):
            if HG._span_ok(tk[i:i + k], win) is not None:
                continue
            span = (tk[i][1], tk[i + k - 1][2], w)
            if w in prev_g:
                prevs.append(span)
            if w in next_g:
                nexts.append(span)
    n_prev, n_next, n_pair, n_near = len(prevs), len(nexts), 0, 0
    for p0, p1, pw in prevs:
        for n0, n1, nw in nexts:
            if n0 < p1:
                continue
            n_pair += 1
            if n0 - p1 > RECLASSIFY_MAX_GAP_MS:
                continue
            n_near += 1
            if any(w in gap_g for tk, _win, words in recs for i, w in enumerate(words)
                   if p0 <= tk[i][1] and tk[i + k - 1][2] <= n1):
                continue
            between = [t[0] for tk, _win, _w in recs for t in tk if p1 <= t[1] and t[2] <= n0]
            return {"run": str(run), "prevGram": " ".join(pw), "prevEndMs": p1, "nextGram": " ".join(nw),
                    "nextStartMs": n0, "gapMs": n0 - p1, "between": between}
    if not n_prev:
        _reclass_reject("heard_prev", f"الشاهد {run}: لا يُسمع في تفريغه مقطعٌ من W_K={k} كلماتٍ من نصّ {surah}:{a - 1} "
                                      f"بثقةٍ كافيةٍ ولا يشاركه نصَّ {surah}:{a}–{b}")
    if not n_next:
        _reclass_reject("heard_next", f"الشاهد {run}: لا يُسمع في تفريغه مقطعٌ من W_K={k} كلماتٍ من نصّ {surah}:{b + 1} "
                                      f"بثقةٍ كافيةٍ ولا يشاركه نصَّ {surah}:{a}–{b}")
    if not n_pair:
        _reclass_reject("heard_order", f"الشاهد {run}: لا يُسمع نصُّ {surah}:{b + 1} بعد نصّ {surah}:{a - 1} في نافذةٍ واحدة")
    if not n_near:
        _reclass_reject("heard_gap", f"الشاهد {run}: بين مقطعَي الآيتين أكثرُ من {RECLASSIFY_MAX_GAP_MS}م.ث — "
                                     f"يتّسع لآيةٍ من {a}–{b} لم يلتقطها النموذج")
    _reclass_reject("heard_between", f"الشاهد {run}: يُسمع بين الآيتين نصٌّ من {surah}:{a}–{b} (‏W_K={k} كلماتٍ متّصلة) "
                                     f"— فالآياتُ ليست غائبةً من الملفّ")


def reclassify_source_truncated(idx, live_sha, key, surah, gap, runs, *, reason, reason_user, loader=None,
                                ref_words=None):
    """يُرجع فهرساً **مداخلُه وسائرُ حقوله خلا `missing.byReason` و`transform`** هي الأصلُ حرفاً، وسجلُّ إعلان `surah` فيه برمز
    `SOURCE_TRUNCATED` بدل `TIMING_UNDER_REPAIR`. ويردّ (‏`SystemExit` موسوماً) عند أيّ شرطٍ لا يتحقّق — انظر رأسَ القسم."""
    import timing_repair                                              # noqa: PLC0415
    import heard_gate as HG                                           # noqa: PLC0415
    import pin_heard as PH                                            # noqa: PLC0415
    from rename_reciter import entries_sha                            # noqa: PLC0415
    loader = loader or PH.load_witness
    ref_words = ref_words or HG.disputed_ref_words
    want = f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz"
    if key != want or not re.fullmatch(r"[0-9a-f]{64}", str(live_sha or "")):
        _reclass_reject("key_live", f"--reclassify-source-truncated للحيّ المنشور وحده ({want}) ببصمةٍ كاملة، لا {key}")
    if type(surah) is not int or not 1 <= surah <= 114:
        _reclass_reject("not_declared", f"سورةٌ واحدةٌ بين 1 و114 لا {surah!r}")
    if not str(reason or "").strip() or not str(reason_user or "").strip():
        _reclass_reject("reason_required", "يلزم --reason و--reason-user (‏الثاني جملةُ المستخدم)")
    bad_terms = banned_terms_error(reason, reason_user)
    if bad_terms:
        _reclass_reject("banned", bad_terms)
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else None
    if not tr:
        _reclass_reject("not_declared", "الأصلُ بلا transform — لا إعلانَ قائماً يُصحَّح رمزُه")
    prior = prior_declarations(idx)
    rec = prior.get(str(surah))
    present = {int(e["ayahId"].split(":")[0]) for e in idx.get("entries") or []}
    if surah in present:
        _reclass_reject("has_entries", f"س{surah} لها مداخلُ في الأصل — الإعلانُ القائم لا يصفها")
    try:
        declared = declared_absent(idx)                         # حارسُ الوحدة المشتركة: رمزٌ ونصٌّ ظاهران ولا مداخل للمعلَن
    except SystemExit as e:
        _reclass_reject("not_declared", str(e))
    if rec is None or surah not in declared:
        _reclass_reject("not_declared", f"س{surah} غيرُ معلَنةٍ كلُّها في الأصل — هذا الوضعُ لا يُعلن جديداً")
    if rec.get("op") != "drop_surah":
        _reclass_reject("not_drop", f"س{surah} إعلانُها {rec.get('op')} لا drop_surah — الحجبُ الجزئيّ بابُه drop_ayahs")
    if rec.get("reasonCode") != RECLASSIFY_FROM_CODE:
        _reclass_reject("code", f"س{surah} رمزُها {rec.get('reasonCode')!r} لا {RECLASSIFY_FROM_CODE} — لا يُصحَّح غيرُه")
    # ── الفجوة ─────────────────────────────────────────────────────────────────────────────────────────────
    a, b = gap
    n = timing_repair._ayah_count(surah)
    if type(a) is not int or type(b) is not int or not 1 <= a <= b <= n:
        _reclass_reject("gap_form", f"فجوةٌ {a}-{b} خارج 1..{n} في س{surah}")
    if a == 1 or b == n:
        _reclass_reject("gap_edge", f"الفجوةُ {a}-{b} تمسّ أوّلَ السورة أو آخرَها — بابُهما الصدرُ والذيلُ المعلَنان لا هذا")
    if (b - a + 1) * 4 <= n:
        _reclass_reject("gap_small", f"الفجوةُ {a}-{b} ({b - a + 1} من {n}) لا تزيد على ربع آيات السورة — بابُها drop_ayahs")
    # ── الشاهدان ───────────────────────────────────────────────────────────────────────────────────────────
    runs = [str(r).strip() for r in (runs or [])]
    if len(runs) < RECLASSIFY_MIN_WITNESSES or len(set(runs)) != len(runs) \
            or any(not _RUN_ID_RE.fullmatch(r) for r in runs):
        _reclass_reject("witness_runs", f"يلزم {RECLASSIFY_MIN_WITNESSES} تشغيلاتٍ متمايزةٍ بمعرّفاتٍ قانونيّة (‏وجد {runs})")
    shas = idx.get("audioSha256") or []
    want_sha = shas[surah - 1] if len(shas) >= surah else None
    if not want_sha:
        _reclass_reject("witness_sha", "لا audioSha256 للسورة في الفهرس — لا يُقابَل به شاهد")
    riwaya = idx.get("riwaya") or "hafs"
    srcs, heard, sigs = {}, {}, {}
    for run in sorted(runs):
        try:
            src = loader(run, surah)                            # ⛔ من مصدر التشغيلة (‏GitHub) لا من ملفٍّ يكتبه المُطلِق
        except (SystemExit, Exception) as e:                    # noqa: BLE001
            _reclass_reject("witness_load", f"الشاهد {run}: تعذّر تحميلُه من مصدره: {str(e)[:160]}")
        if not isinstance(src, dict) or int(src.get("surah") or 0) != surah or src.get("riwaya") != riwaya:
            _reclass_reject("witness_surah", f"الشاهد {run}: ليس لسورة {surah} برواية {riwaya}")
        if src.get("sha256") != want_sha:
            _reclass_reject("witness_sha", f"الشاهد {run}: بصمةُ الصوت {str(src.get('sha256'))[:8]} غيرُ audioSha256 للسورة "
                                           f"{str(want_sha)[:8]}")
        if src.get("model") not in PH.W_MODELS or src.get("computeType") != "float32":
            _reclass_reject("witness_model", f"الشاهد {run}: {src.get('model')}/{src.get('computeType')} غيرُ مقبول")
        srcs[run] = HG.disputed_src_rec(src)
        sigs[run] = (src.get("model"), tuple(sorted((k, tuple(v.get("windowMs") or ()))
                                                    for k, v in (src.get("ayahs") or {}).items())))
        heard[run] = heard_gap_evidence(src, riwaya, surah, a, b, ref_words, run)
    if len(set(sigs.values())) != len(sigs):
        _reclass_reject("witness_diff", "الشاهدان بالنموذج نفسِه والنوافذ نفسِها — ليسا مستقلَّين")
    # ── البناء ─────────────────────────────────────────────────────────────────────────────────────────────
    miss = json.loads(json.dumps(idx.get("missing") or {}))
    ids13 = [i for i in (miss.get("ids") or []) if str(i).startswith(f"{surah}:")]
    br = dict(miss.get("byReason") or {})
    k_from, k_to = promote.REASON_KEYS[RECLASSIFY_FROM_CODE], promote.REASON_KEYS[RECLASSIFY_TO_CODE]
    if len(ids13) != n or int(br.get(k_from, 0) or 0) < len(ids13):
        _reclass_reject("counts", f"missing لا يعدّ آيات س{surah} ({len(ids13)}/{n}) تحت {k_from} ({br.get(k_from, 0)}) — "
                                  "العدّادُ لا يُنقَل ما لم يكن مسجَّلاً")
    br[k_from] -= len(ids13)
    if not br[k_from]:
        br.pop(k_from)
    br[k_to] = int(br.get(k_to, 0) or 0) + len(ids13)
    miss["byReason"] = br

    old_excused = promote.truncation_excused(idx)
    decls = {k: dict(v) for k, v in prior.items()}
    decls[str(surah)] = {"op": "drop_surah", "reasonCode": RECLASSIFY_TO_CODE, "reasonUser": reason_user, "reason": reason}
    keep = {k: v for k, v in tr.items()
            if k not in ("op", "fromSha256", "fromKey", "by", "at", "droppedEntries", "movedEntries",
                         "addedEntries", "removedEntries", "entriesSha256", "parentEntriesSha256", "declarations")}
    # الرمزُ العلويّ (‏يقرؤه كلُّ مَن لا يجد سجلَّ السورة) يتبع السورةَ المصحَّحة إن كان يصفها وحدَها، وإلا يبقى حرفاً.
    top_is_this = (tr.get("reasonCode"), tr.get("reasonUser")) == (rec.get("reasonCode"), rec.get("reasonUser"))
    others_keep = any(d.get("reasonCode") == RECLASSIFY_FROM_CODE for k, d in decls.items() if k != str(surah))
    if top_is_this and not others_keep:
        keep.update(reasonCode=RECLASSIFY_TO_CODE, reasonUser=reason_user, reason=reason)
    timing_rec = None
    if isinstance(keep.get("timingRepair"), dict) and str(surah) in keep["timingRepair"]:
        keep["timingRepair"] = {k: v for k, v in keep["timingRepair"].items() if k != str(surah)}
        timing_rec = tr["timingRepair"][str(surah)]
        if not keep["timingRepair"]:
            keep.pop("timingRepair")
    esha = entries_sha(idx["entries"])
    out = dict(idx)
    out["missing"] = miss
    out["transform"] = {
        **keep,
        "declarations": decls,
        "op": merged_op(decls),
        "fromSha256": live_sha,
        "fromKey": key,
        "droppedEntries": 0, "movedEntries": 0, "addedEntries": 0, "removedEntries": 0,
        "entriesSha256": esha,
        "parentEntriesSha256": esha,
        "reclassify": {**(tr.get("reclassify") if isinstance(tr.get("reclassify"), dict) else {}),
                       str(surah): {"from": RECLASSIFY_FROM_CODE, "to": RECLASSIFY_TO_CODE, "gap": [a, b],
                                    "maxGapMs": RECLASSIFY_MAX_GAP_MS, "witnesses": srcs, "heard": heard,
                                    "movedAyahs": len(ids13), "replacedRecord": dict(rec),
                                    **({"replacedTimingRepair": timing_rec} if timing_rec is not None else {}),
                                    "replacedOp": tr.get("op")}},
        "by": "drop_surah --reclassify-source-truncated",
        "at": int(time.time() * 1000),
    }
    # ⛔ تحقّقٌ بعديّ على المخرَج نفسِه: لا يُرفع ما يخالف الوعد ولو أخطأ البناءُ أعلاه.
    if out["entries"] is not idx["entries"] or entries_sha(out["entries"]) != esha:
        _reclass_reject("post", "المداخلُ تبدّلت")
    if tr.get("entriesSha256") and tr["entriesSha256"] != esha:
        _reclass_reject("post", f"entriesSha256 في الأصل {tr['entriesSha256'][:12]}… لا يطابق مداخلَه {esha[:12]}…")
    if {k: v for k, v in out.items() if k not in ("transform", "missing")} \
            != {k: v for k, v in idx.items() if k not in ("transform", "missing")}:
        _reclass_reject("post", "حقلٌ خارج transform وmissing تبدّل")
    if (out["missing"]["ids"], out["missing"]["count"]) != (idx["missing"]["ids"], idx["missing"]["count"]) \
            or sum(out["missing"]["byReason"].values()) != sum((idx["missing"].get("byReason") or {}).values()):
        _reclass_reject("post", "ids أو count أو مجموعُ byReason في missing تبدّل")
    got, was = prior_declarations(out), prior
    if set(got) != set(was) or any(got[k] != was[k] for k in was if k != str(surah)) \
            or got[str(surah)].get("op") != was[str(surah)].get("op"):
        _reclass_reject("post", "إعلانٌ آخر أُضيف أو حُذف أو تبدّل — لا يُمسّ إلا رمزُ السورة المسمّاة")
    codes_old, codes_new = promote.declared_surah_codes(tr), promote.declared_surah_codes(out["transform"])
    if codes_new != {**codes_old, surah: RECLASSIFY_TO_CODE} or declared_absent(out) != declared:
        _reclass_reject("post", f"رموزُ السور في المخرَج ليست الأصلَ إلا س{surah}: {codes_new} ⇐ {codes_old}")
    if promote.truncation_excused(out) - old_excused != len(ids13):
        _reclass_reject("post", "إعفاءُ البتر لا يزيد بعدد آيات السورة بالضبط")
    for k in sorted(out["transform"].get("truncatedTail") or {}, key=int):
        ok, why = promote.declared_truncated_tail(out, k)
        if not ok:
            _reclass_reject("post", f"س{k}: إعلانُ الذيل لا يصحّ في المخرَج: {why}")
    for k in sorted(out["transform"].get("truncatedGaps") or {}, key=int):
        ok, why = promote.declared_truncated_gaps(out, k)
        if not ok:
            _reclass_reject("post", f"س{k}: الحجبُ الوسطيّ لا يصحّ في المخرَج: {why}")
    return out



def _inherited_timing_evidence(idx, prior, surahs, path):
    """{سورة: سجلّ} لسورٍ معلَنةٍ سلفاً بـTIMING_UNDER_REPAIR يُجدَّد دليلُها — أو {} بلا ملفّ. يردّ عند أيّ شرطٍ لا يتحقّق."""
    if not path:
        return {}
    import timing_repair                                              # noqa: PLC0415
    try:
        ev = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"⛔ [inherited_ev:read] تعذّرت قراءة --timing-evidence-inherited: {e}")
    if not isinstance(ev, dict) or not ev:
        raise SystemExit("⛔ [inherited_ev:empty] --timing-evidence-inherited بلا سجلّ")
    present = {str(e.get("ayahId") or "").split(":", 1)[0] for e in idx.get("entries") or []}
    new = {str(n) for n in surahs}
    out = {}
    for k, rec in ev.items():
        k = str(k)
        if not k.isdigit() or k in new:
            raise SystemExit(f"⛔ [inherited_ev:not_inherited] س{k}: ليست سورةً معلَنةً سلفاً خارج ما يُسقط الآن")
        p = prior.get(k) or {}
        if p.get("op") != "drop_surah" or p.get("reasonCode") != "TIMING_UNDER_REPAIR":
            raise SystemExit(f"⛔ [inherited_ev:code] س{k}: إعلانُها {p.get('op')}/{p.get('reasonCode')} "
                             "لا drop_surah/TIMING_UNDER_REPAIR")
        if k in present:
            raise SystemExit(f"⛔ [inherited_ev:has_entries] س{k} لها مداخلُ في الأصل")
        why = timing_repair.evidence_error(idx, int(k), rec)
        if why:
            raise SystemExit(f"⛔ [inherited_ev:evidence] س{k}: دليلُ TIMING_UNDER_REPAIR مردود: {why}")
        out[k] = rec
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, help="مفتاح الفهرس على الدلو")
    ap.add_argument("--sha", required=True, help="بصمته المتوقَّعة (تحقّقٌ لا زينة)")
    ap.add_argument("--surah", required=True,
                    help="سورةٌ أو أكثر مفصولةً بفاصلة — تُسقط **معاً** في "
                         "تحويلٍ واحد لا في تحويلين متسلسلين، فالأثر يبقى "
                         "بصمةً واحدة عن الأصل لا سلسلةً يصعب تتبّعها")
    ap.add_argument("--reason", required=True,
                    help="السجلُّ الكامل — للمشرف والمراجعة، لا للمستخدم")
    # ⛔ **السببُ المعروضُ غيرُ السبب المسجَّل** (‏قياسُ جلسة الواجهة 2026-09-08):
    #    كتبتُ سجلّاً من ثلاثمئة حرفٍ فيه «−80.8 د.ب» و«server16» و«441 عنصراً»
    #    ثم عُرض على قارئٍ في شاشة 320dp، **فدفع الدعوةَ وزرَّها خارج الشاشة**
    #    فقرأ لوماً طويلاً بلا مخرجٍ يراه — وهو نقيضُ غرض البطاقة.
    #    ⇒ **حقلان لا واحد**: `reason` سجلٌّ كامل يبقى كما هو، و`reasonUser`
    #    جملةٌ واحدةٌ للقارئ العاديّ.
    ap.add_argument("--reason-user",
                    help="جملةٌ واحدةٌ تُعرض للمستخدم (‏دون 120 حرفاً)")
    # ⛔ **ورمزٌ يُترجَم** — والنصُّ وحدَه لا يكفي: مَن يقرأ بالسواحيلية كان
    #    يرى عنواناً بلغته وسبباً بالعربية. فالرمزُ يُخرّط في التطبيق إلى نصٍّ
    #    مترجَم، ويبقى `reasonUser` احتياطاً حين لا يعرف التطبيقُ الرمز.
    ap.add_argument("--reason-code",
                    choices=["NO_PUBLISHED_RECORDING", "SOURCE_TRUNCATED",
                             "SOURCE_CORRUPT", "OTHER", "TIMING_UNDER_REPAIR"],
                    help="رمزٌ ثابتٌ يُترجمه التطبيق. ‏TIMING_UNDER_REPAIR (حجبٌ مؤقّتٌ لتوقيتٍ يُسمع على صوت غيره) "
                         "يشترط --timing-evidence بشاهدَي Whisper مُتحقَّقٍ من مضمونهما")
    ap.add_argument("--timing-evidence-inherited",
                    help="ملفُّ JSON بصيغة --timing-evidence لسورٍ **معلَنةٍ سلفاً** بـTIMING_UNDER_REPAIR: يُجدَّد سجلُّ دليلها "
                         "(‏evidence_error على الأصل) بلا مسّ إعلانها — تدقيق 2026-12-01")
    ap.add_argument("--timing-evidence",
                    help="ملفُّ JSON: {\"<سورة>\": {\"probes\": [{ayah, startMs, heardAyah}], \"witnesses\": {<تشغيلة>: سجلّ}}} "
                         "لكلّ سورةٍ تُسقط برمز TIMING_UNDER_REPAIR (‏انظر timing_repair.py)")
    ap.add_argument("--yes", action="store_true", help="ارفع (الافتراض عرضٌ فقط)")
    ap.add_argument("--declare-absent", action="store_true",
                    help="السورةُ غائبةٌ سلفاً — يُعلَن غيابُها بسببه بلا حذفِ شيء")
    # ⛔⛔ **نقصٌ جزئيّ داخل سورةٍ تعمل** (2026-09-09): `--declare-absent` لا
    #    يصلح له، وقد كاد يكلّفني **154 آيةً عاملة** حين أجريتُه جافّاً على
    #    `mukhtar_haj` [20,41] — فالرايةُ تعني «لا تحذف إن لم يكن ثمّة ما
    #    يُحذف»، فإن وُجدت مداخلُ حذفتها. والحالةُ الشائعة أنّ المصدر نشر
    #    السورةَ **ناقصةَ الذيل**: 102 من 135 في طه، و149 من 165 في الأنعام.
    #    ⇒ فبيانُ الغياب كان ثمنُه إسقاطَ ما يعمل، **وذلك ينقض المقصود**.
    # ✅ والحلّ: الآياتُ الغائبةُ **محسوبةٌ سلفاً** في `missing.ids` تحت
    #    `unknown` — فلا تحتاج قائمةً جديدة، إنما تحتاج أن يُسمّى سببُها.
    #    فهذا الوضعُ **يُصنّف ولا يحذف**: صفرُ مداخل تُمَسّ، والعقدُ لا يتغيّر.
    ap.add_argument("--declare-gap", action="store_true",
                    help="السورةُ تعمل وبعضُ آياتها غائبٌ — يُسمّى سببُ النقص "
                         "بلا حذفِ مدخلٍ واحد")
    # ⭐ إعادةُ تأكيد إعلاناتٍ قائمةٍ حرفاً (‏انظر `reaffirm`): لا يُعلن جديداً ولا يمسّ مدخلاً، ويلزمه دليلُ الحجب الأصليّ.
    ap.add_argument("--reaffirm", action="store_true",
                    help="أعد كتابة إعلاناتٍ قائمةٍ في الحيّ حرفاً بـop صادق (‏بعد graft_surahs ونحوه) — لا إعلانَ جديد")
    ap.add_argument("--evidence",
                    help="مع --reaffirm وحده: ملفُّ الدليل تحت ops/evidence/ الذي استند إليه الحجبُ الأصليّ")
    # ⭐ تصحيحُ رمز إعلانٍ قائمٍ إلى بتر المصدر بدليلِ سماعٍ (‏انظر `reclassify_source_truncated`): لا إعلانَ جديد ولا مسّ مدخل.
    ap.add_argument("--reclassify-source-truncated", action="store_true", dest="reclassify",
                    help="صحّح رمزَ إعلان سورةٍ محجوبةٍ كلِّها من TIMING_UNDER_REPAIR إلى SOURCE_TRUNCATED "
                         "(‏يلزمه --witness-runs و--gap و--reason و--reason-user)")
    ap.add_argument("--witness-runs",
                    help="مع --reclassify-source-truncated وحده: تشغيلتا whisper_witness (‏أو أكثر) مفصولةً بفاصلة")
    ap.add_argument("--gap", help="مع --reclassify-source-truncated وحده: الفجوةُ A-B (‏مثل 14-24)")
    a = ap.parse_args()
    if a.evidence and not a.reaffirm:
        raise SystemExit("⛔ [reaffirm:flags] --evidence لا يكون إلا مع --reaffirm")
    if a.reaffirm and (a.declare_gap or a.declare_absent or a.timing_evidence):
        raise SystemExit("⛔ [reaffirm:flags] --reaffirm لا يجتمع مع --declare-gap ولا --declare-absent ولا --timing-evidence "
                         "— فهو لا يُعلن شيئاً جديداً")
    if (a.witness_runs or a.gap) and not a.reclassify:
        raise SystemExit("⛔ [reclassify:flags] --witness-runs و--gap لا يكونان إلا مع --reclassify-source-truncated")
    if a.reclassify:
        if a.reaffirm or a.declare_gap or a.declare_absent or a.timing_evidence or a.evidence:
            raise SystemExit("⛔ [reclassify:flags] --reclassify-source-truncated لا يجتمع مع --reaffirm ولا --declare-gap "
                             "ولا --declare-absent ولا --timing-evidence ولا --evidence — فهو لا يُعلن شيئاً جديداً")
        if a.reason_code not in (None, "SOURCE_TRUNCATED"):
            raise SystemExit("⛔ [reclassify:flags] الرمزُ الجديد SOURCE_TRUNCATED ضمناً؛ --reason-code لا يُعطى غيرَه")
        if not a.witness_runs or not a.gap or not (a.reason_user or "").strip():
            raise SystemExit("⛔ [reclassify:flags] يلزم --witness-runs و--gap و--reason-user")
        if len([x for x in str(a.surah).replace("،", ",").split(",") if x.strip()]) != 1:
            raise SystemExit("⛔ [reclassify:flags] سورةٌ واحدةٌ في --surah")
    if a.declare_gap and a.declare_absent:
        raise SystemExit("⛔ --declare-gap و--declare-absent وضعان متناقضان: "
                         "الأوّلُ لسورةٍ تعمل وينقصها بعضُ آياتها، والثاني "
                         "لسورةٍ لا مدخلَ لها. فاختر ما يصفه القياس.")

    # ⛔⛔ **حقلُ `reason` يُشحن ويُعرض للمستخدم** (‏وراء «التفاصيل» في التطبيق)
    #    — فلا يُكتب فيه شأنٌ داخليّ. كتبتُ فيه «إذن المالك النصّي» ونصَّ كلامه
    #    فظهر ذلك في تطبيقٍ يقرأه الناس (‏أمر المالك 2026-09-08: «هذا لا داعي له
    #    وليس موضع شيء كهذا»). **والسجلُّ الإداريّ موضعُه المستودع**
    #    (`docs/qa/DROPPED_SURAHS.md`) لا ترويسةُ فهرسٍ منشور.
    #    ⇒ يُردّ كلُّ نصٍّ يحمل أثرَ حوكمةٍ داخلية، ويُقال للكاتب أين يضعه.
    _banned = banned_terms_error(a.reason, a.reason_user)
    if _banned:
        raise SystemExit(_banned)

    if a.reaffirm:
        cl, bucket = promote.s3()
        body = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
        live = hashlib.sha256(body).hexdigest()
        if not live.startswith(a.sha.rstrip(".")):
            raise SystemExit(f"⛔ البصمة لا تطابق: الحيّة {live[:16]}… والمطلوبة {a.sha}")
        idx = json.loads(gzip.decompress(body).decode("utf-8"))
        surahs = [int(x) for x in str(a.surah).replace("،", ",").split(",") if x.strip()]
        out = reaffirm(idx, live, a.key, surahs, a.evidence, reason=a.reason,
                       reason_code=a.reason_code, reason_user=a.reason_user)
        blob = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
        new_sha = hashlib.sha256(blob).hexdigest()
        target = f"timings-staging/{idx.get('riwaya')}/{idx.get('reciterId')}.{new_sha[:8]}.jz"
        r = out["transform"]["reaffirm"]
        print(f"إعادةُ تأكيد: {a.key} ({live[:12]}…) · op {r['replacedOp'][:40]!r} ⇐ {out['transform']['op']!r}")
        print(f"المداخل {len(out['entries'])} بلا تغيير (‏entriesSha256 {out['transform']['entriesSha256'][:12]}…) · "
              f"الدليل {r['evidence']['path']} · الربط {r['evidence']['link']}")
        print(f"إلى {target} ({len(blob)} بايت · بصمة {new_sha[:12]}…)")
        if not a.yes:
            print("(عرضٌ فقط — أضف --yes للرفع)")
            return
        cl.put_object(Bucket=bucket, Key=target, Body=blob, ContentType="application/gzip")
        got = cl.head_object(Bucket=bucket, Key=target)["ContentLength"]
        print(f"↑ رُفع · الدلو {got} · المحلّي {len(blob)} → {'✅' if got == len(blob) else '❌'}")
        return

    if a.reclassify:
        cl, bucket = promote.s3()
        body = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
        live = hashlib.sha256(body).hexdigest()
        if not live.startswith(a.sha.rstrip(".")):
            raise SystemExit(f"⛔ البصمة لا تطابق: الحيّة {live[:16]}… والمطلوبة {a.sha}")
        idx = json.loads(gzip.decompress(body).decode("utf-8"))
        s0 = int(str(a.surah).replace("،", ",").split(",")[0])
        runs = [x.strip() for x in str(a.witness_runs).replace("،", ",").split(",") if x.strip()]
        out = reclassify_source_truncated(idx, live, a.key, s0, parse_gap(a.gap), runs,
                                          reason=a.reason, reason_user=a.reason_user)
        blob = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
        new_sha = hashlib.sha256(blob).hexdigest()
        target = f"timings-staging/{idx.get('riwaya')}/{idx.get('reciterId')}.{new_sha[:8]}.jz"
        r = out["transform"]["reclassify"][str(s0)]
        print(f"تصحيحُ رمز: {a.key} ({live[:12]}…) · س{s0}: {r['from']} ⇐ {r['to']} · الفجوة {r['gap'][0]}-{r['gap'][1]} · "
              f"آياتٌ منقولةٌ في العدّاد {r['movedAyahs']}")
        for run, h in sorted(r["heard"].items()):
            print(f"  شاهد {run}: «{h['prevGram']}» ثمّ «{h['nextGram']}» بعد {h['gapMs']}م.ث")
        print(f"المداخل {len(out['entries'])} بلا تغيير (‏entriesSha256 {out['transform']['entriesSha256'][:12]}…) · "
              f"op {r['replacedOp']!r} ⇐ {out['transform']['op']!r}")
        print(f"إلى {target} ({len(blob)} بايت · بصمة {new_sha[:12]}…)")
        if not a.yes:
            print("(عرضٌ فقط — أضف --yes للرفع)")
            return
        cl.put_object(Bucket=bucket, Key=target, Body=blob, ContentType="application/gzip")
        got = cl.head_object(Bucket=bucket, Key=target)["ContentLength"]
        print(f"↑ رُفع · الدلو {got} · المحلّي {len(blob)} → {'✅' if got == len(blob) else '❌'}")
        return

    if a.reason_code == "TIMING_UNDER_REPAIR" and (a.declare_gap or a.declare_absent):
        raise SystemExit("⛔ TIMING_UNDER_REPAIR لإسقاط سورٍ حاضرةٍ فعلاً فقط، لا مع --declare-gap ولا --declare-absent")
    if a.timing_evidence and a.reason_code != "TIMING_UNDER_REPAIR":
        raise SystemExit("⛔ --timing-evidence لا يكون إلا مع --reason-code TIMING_UNDER_REPAIR")
    cl, bucket = promote.s3()
    body = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
    live = hashlib.sha256(body).hexdigest()
    if not live.startswith(a.sha.rstrip(".")):
        raise SystemExit(f"⛔ البصمة لا تطابق: الحيّة {live[:16]}… والمطلوبة {a.sha}")
    idx = json.loads(gzip.decompress(body).decode("utf-8"))

    surahs = [int(x) for x in str(a.surah).replace("،", ",").split(",") if x.strip()]
    prefixes = tuple(f"{n}:" for n in surahs)
    dropped = [e for e in idx["entries"] if e["ayahId"].startswith(prefixes)]
    # ⛔ **وضعُ التصنيف لا الحذف**: `--declare-gap` **لا يُسقط مدخلاً**، فقائمةُ
    #    المحذوف تبقى فارغةً عمداً ويمرّ الفهرسُ كما هو. وشرطُه أن تكون السورةُ
    #    **حاضرةً وناقصةً معاً** — فحاضرةٌ تامّةٌ لا نقصَ فيها يُعلَن، وغائبةٌ
    #    كلُّها بابُها `--declare-absent`. والخلطُ بينهما يعرض على المستخدم
    #    وصفاً لا يطابق ما يراه، وذاك أسوأُ من الصمت.
    if a.declare_gap:
        if not dropped:
            raise SystemExit(
                f"⛔ السور {surahs} لا مدخلَ لها أصلاً — وهذا بابُ "
                f"--declare-absent لا --declare-gap.")
        dropped = []
    elif not dropped and not a.declare_absent:
        raise SystemExit(f"⛔ لا مداخل للسور {surahs} في هذا الفهرس "
                         f"— وإن كان غيابُها هو المقصود فأعلنه بـ--declare-absent")
    if not dropped and not a.declare_gap:
        # ⛔ **إعلانُ غيابٍ قائم — لا حذفُ شيء** (2026-09-08، بإذن المالك النصّيّ):
        #    سورةٌ غائبةٌ أصلاً يردّها الحارسُ «سورٌ غائبةٌ كلياً» فيحجب القارئَ
        #    كلَّه أبداً. والحجبُ صحيحٌ ما دام الغيابُ **صامتاً**؛ فإن ثبت أنّ
        #    الصوتَ لا وجودَ له وأُذن نصّاً، فالصوابُ أن يُعلَن الغيابُ بسببه
        #    لا أن يُترك بلا بيان. **والإعلانُ لا يحذف بايتاً** — إنما يكتب في
        #    التحويل `drop_surah:<n>` وسببَه، فيتحوّل الغيابُ من «عطبٍ مجهول»
        #    إلى «قرارِ منتَجٍ يُعرض على المستخدم».
        print(f"ℹ️ السورُ {surahs} غائبةٌ سلفاً — يُكتب إعلانُ الغياب وسببُه، "
              f"ولا يُحذف مدخلٌ واحد.")
    # ⛔ **وفي وضع التصنيف يبقى كلُّ مدخل**: حسبتُ `kept` أوّلاً باستثناء السور
    #    المذكورة، فسقط 154 مدخلاً في وضعٍ لا يحذف شيئاً — **وكشفه حارسُ العقد**
    #    (‏6034 + 48 ≠ 6236) لا عينِي. فالحارسُ الذي يجمع الحاضرَ والغائبَ
    #    ويقابله بالمجموع هو الذي منع فهرساً مبتوراً من الرفع.
    # ⭐ حجبٌ مؤقّتٌ بـTIMING_UNDER_REPAIR: لكلّ سورةٍ تُسقط دليلٌ يُتحقَّق من مضمونه (‏شاهدا Whisper من تشغيلتين متمايزتين
    #    وبصمةُ الصوت) بالدالّة نفسِها التي يعيد بها الفحصُ البنيويّ حكمَه — وإلا رُدّ الإسقاط قبل أن يُرفع شيء.
    _timing = {}
    if a.reason_code == "TIMING_UNDER_REPAIR":
        import timing_repair                                              # noqa: PLC0415
        try:
            _ev = json.loads(Path(a.timing_evidence).read_text(encoding="utf-8")) if a.timing_evidence else None
        except (OSError, ValueError) as e:
            raise SystemExit(f"⛔ تعذّرت قراءة --timing-evidence: {e}")
        if not isinstance(_ev, dict) or {str(k) for k in _ev} != {str(n) for n in surahs}:
            raise SystemExit(f"⛔ --timing-evidence يلزمه سجلٌّ لكلّ سورةٍ تُسقط {surahs} ولا غيرِها")
        for n in surahs:
            _why = timing_repair.evidence_error(idx, n, _ev.get(str(n)))
            if _why:
                raise SystemExit(f"⛔ س{n}: دليلُ TIMING_UNDER_REPAIR مردود: {_why}")
            _timing[str(n)] = _ev[str(n)]
    kept = (list(idx["entries"]) if a.declare_gap
            else [e for e in idx["entries"] if not e["ayahId"].startswith(prefixes)])

    # **الفهرس القديم بلا وسم اكتمال:** يُبنى الوسم من المداخل نفسها، والغياب
    # الذي لا نعرف سببه يُسمّى **`unknown` ولا يُخترع له سبب** — فالتحويل يصف
    # ما فعل، ولا يدّعي علماً بما لم يقسه. (‏وقع فعلاً: `3siri` و`abkar` بُنيا
    # قبل الوسم، فكان العقد يختلّ: 2038 + 16 ≠ 6236.)
    miss = dict(idx.get("missing") or {})
    if not miss.get("byReason"):
        present = {e["ayahId"] for e in idx["entries"]}
        total = AYAH_TOTAL_OF(idx)
        every = []
        counts = SURAH_AYAHS_OF(idx)
        for sn, n in enumerate(counts, start=1):
            every += [f"{sn}:{i}" for i in range(1, n + 1)]
        absent = [x for x in every if x not in present]
        miss = {"count": len(absent), "byReason": {"unknown": len(absent)},
                "ids": absent,
                "note": "الفهرس بُني قبل وسم الاكتمال، فسببُ غيابه غير مقيس"}
        assert len(present) + len(absent) == total
    reasons = dict(miss.get("byReason") or {})
    # ⛔ **العدّادُ برمزه** (‏تشديد 2026-11-10): كان كلُّ محذوفٍ يُعدّ في `source_truncated` أيّاً كان رمزُه، فيُعفى
    #    حجبٌ مؤقّتٌ (‏OTHER) من عتبة الغياب ومن MIN_COV كأنّه بترُ مصدر. الآن لكلّ رمزٍ مفتاحُه، وبلا رمزٍ `unknown`.
    _rkey = promote.REASON_KEYS.get(a.reason_code, "unknown")
    if dropped:
        reasons[_rkey] = reasons.get(_rkey, 0) + len(dropped)
    # ✅ **التصنيف**: الآياتُ الغائبةُ من هذه السور محسوبةٌ سلفاً في `ids` تحت
    #    `unknown` — فيُنقل عددُها إلى `source_truncated` **ولا يُضاف مدخلٌ ولا
    #    يُحذف**، فالعقدُ (‏حاضر + غائب = المجموع) لا يتغيّر بحرف.
    gap_ids = []
    if a.declare_gap:
        _pfx = tuple(f"{n}:" for n in surahs)
        gap_ids = [i for i in (miss.get("ids") or []) if str(i).startswith(_pfx)]
        if not gap_ids:
            raise SystemExit(
                f"⛔ السور {surahs} حاضرةٌ **تامّةٌ** لا نقصَ فيها — فلا غيابَ "
                f"يُعلَن. (‏والإعلانُ على تامٍّ يعرض للمستخدم وصفاً لا يطابق "
                f"ما يراه.)")
        # ⛔ **ولا يُفترض اسمُ الدلو العامّ**: كتبتُ أوّلاً سحباً من `unknown`
        #    وحدَه، فلمّا نُشر `nasser_almajed` كان دلوُه `no-align` فنُقل
        #    **صفر** وبقي `source_truncated: 0` — إعلانٌ صحيحٌ ومحاسبةٌ كاذبة.
        #    (‏كشفه أنّي قرأتُ `byReason` من الفهرس المنشور بعد الرفع.)
        # ⇒ تُستنزف الدلاءُ العامّةُ كلُّها بالترتيب، وما لم يُوجد له دلوٌ عامّ
        #    يبقى عددُه في `transform.gapAyahs` — وهو مصدرُ الحقيقة للتطبيق.
        _need = len(gap_ids) if _rkey != "unknown" else 0
        for _generic in ("unknown", "no-align", "no_align", "unaligned"):
            if _need <= 0:
                break
            _have = reasons.get(_generic, 0)
            if not _have:
                continue
            _take = min(_need, _have)
            reasons[_generic] = _have - _take
            if not reasons[_generic]:
                reasons.pop(_generic)
            reasons[_rkey] = reasons.get(_rkey, 0) + _take
            _need -= _take
        if _need:
            print(f"⚠️ {_need} آيةً لم يُوجد لها دلوٌ عامٌّ في byReason — "
                  f"عددُها الصحيح في transform.gapAyahs.")
        print(f"ℹ️ نقصٌ جزئيّ: {len(gap_ids)} آيةً غائبةً في السور {surahs} "
              f"سُمّي سببُها، و**صفرُ مداخل حُذفت**.")
    if reasons.get("unknown"):                        # المُسقَط كان محسوباً حاضراً
        pass
    ids = list(miss.get("ids") or []) + [e["ayahId"] for e in dropped]
    miss.update({"count": (miss.get("count") or 0) + len(dropped),
                 "byReason": reasons, "ids": sorted(ids, key=lambda s: (
                     int(s.split(":")[0]), int(s.split(":")[1])))})

    out = dict(idx)
    out["entries"] = kept
    out["missing"] = miss
    # ⛔ **سجلُّ السورة يُسقط معها** (‏2026-10-03 · ‏iraoui_warsh.9de826e5 س41): كان
    #    الإسقاطُ يحذف المداخلَ ويُبقي `engineBySurah["41"]` بمحرّكٍ آخر، فيطلب
    #    `census_gate` إحصاءً شاملاً لسورةٍ لا مدخلَ لها ويُعيد الإحصاءُ «لا سور كافية»
    #    فلا تُرقّى أبداً. فالترويسةُ تصف سورةً لا تُشحن، وذاك كذبٌ على كلّ حارسٍ يقرؤها.
    #    ⇒ تُحذف السورُ المُسقطةُ كلُّها من خرائط السور. ولا يمسّ هذا سورةً حاضرة:
    #    كلُّ سورةٍ باقيةٍ بمحرّكٍ آخر يبقى سجلُّها ويلزمها الإحصاءُ كما كان.
    if not a.declare_gap:
        out.update(pruned_surah_maps(idx, surahs))
    out["lowCount"] = sum(1 for e in kept if e.get("confBand") == "LOW")
    # ⭐ **إعلانُ الذيل المبتور يُورَّث لا يُمحى** (أمر المالك 2026-10-02): مرشّحُ
    #    `--truncated-tail` يحمل في `transform.truncatedTail` أيَّ سورةٍ نُشرت بادئتُها
    #    1..N وذيلُها غائبٌ ببتر المصدر — وحارسُ البتر في الترقية يقرؤه ليفرّق بين
    #    «توقيتٍ تامّ الظاهر على صوتٍ ناقص» (ممنوع) و«بادئةٍ معلَنةِ الذيل» (مقبولة).
    #    وتصنيفُ النقص هنا يستبدل الترويسةَ كلَّها، فيُحمل الحقلُ معه بشرط أن تكون
    #    سورتُه من السور المعلَنة الآن ومداخلُها هي البادئةُ المسمّاة لا غير.
    _tt = {}
    if a.declare_gap and isinstance(idx.get("transform"), dict):
        for _s, _v in (idx["transform"].get("truncatedTail") or {}).items():
            if int(_s) not in surahs or not isinstance(_v, dict):
                continue
            _have = sorted(int(e["ayahId"].split(":")[1]) for e in kept
                           if e["ayahId"].startswith(f"{_s}:"))
            if _have != list(range(1, int(_v.get("published") or 0) + 1)):
                raise SystemExit(f"⛔ س{_s}: إعلانُ الذيل المبتور يقول بادئةً حتى "
                                 f"{_v.get('published')} ومداخلُها {len(_have)} — لا يُورَّث كذب")
            _tt[_s] = _v
    # ⭐ وفي وضع الإسقاط يُحمل إعلانُ ذيلٍ مبتورٍ لسورةٍ أخرى بشروطه (‏`carried_declared_tails`)،
    #    ويُلحق `declare_gap:س` بالعمليّة بعد `drop_surah:` فيقرؤهما الحارسان كليهما.
    # ⭐ **كلُّ إعلانٍ سابقٍ يُورَّث حرفاً برمزه ونصّه في حقله** (‏قرار القائد 2026-11-10 · akri_qalun.b99e3573):
    #    والإسقاطُ الجديدُ يأخذ رمزَه هو، و`op` يضمّ القديمَ والجديد، ولا يُكتب رمزان في حقلٍ واحد.
    #    ⛔ وإعلانٌ جديدٌ لسورةٍ أُعلنت سلفاً يمحو سجلَّها ⇒ مردود (‏لا يُمحى إعلانٌ بحال).
    prior = prior_declarations(idx)
    _again = sorted({str(n) for n in surahs} & set(prior), key=int)
    if _again:
        raise SystemExit(f"⛔ السور {_again} معلَنةٌ سلفاً في الأصل ({ {k: prior[k].get('op') for k in _again} }) "
                         f"— إعلانٌ جديدٌ لها يمحو السابق. لا يُحذف إعلانٌ قائم.")
    if prior and (not a.reason_code or not (a.reason_user or "").strip()):
        raise SystemExit("⛔ الأصلُ يحمل إعلاناتٍ لسورٍ أخرى، والإسقاطُ الجديد بلا --reason-code و--reason-user "
                         "⇒ لا سجلَّ له يقف بجانبها. اذكرهما.")
    decls = {k: dict(v) for k, v in prior.items()}
    for n in surahs:
        decls[str(n)] = {"op": "declare_gap" if a.declare_gap else "drop_surah",
                         **({"reasonCode": a.reason_code} if a.reason_code else {}),
                         **({"reasonUser": a.reason_user} if a.reason_user else {}),
                         "reason": a.reason}
    _keep_decl = []
    if not a.declare_gap:
        _tt, _keep_decl = carried_declared_tails(idx, kept, surahs, a.reason_code, a.reason_user,
                                                 prior=prior if prior else None)
    _ptr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    # ⭐ وما في الأصل من إعلانٍ في حقله يُنقل كما هو: الذيلُ (‏أعلاه بشروطه) · الحجبُ الوسطيّ · الغيابُ الموروث.
    _gaps = {k: v for k, v in ((_ptr.get("truncatedGaps") or {}).items()) if k in prior}
    _inh = list(_ptr.get("dropSurah") or [])
    # ⭐ دليلُ الحجب المؤقّت الموروث يُنقل حرفاً لسورٍ ما زالت معلَنةً بالرمز نفسِه، ويُضاف إليه الجديد.
    _timing_all = {k: v for k, v in ((_ptr.get("timingRepair") or {}).items())
                   if k in prior and prior[k].get("reasonCode") == "TIMING_UNDER_REPAIR"}
    _timing_all.update(_timing)
    # ⭐ (‏تدقيق 2026-12-01) **تجديدُ دليل حجبٍ مؤقّتٍ موروث** بلا مسّ إعلانه: سجلُّ `timingRepair` لسورةٍ معلَنةٍ سلفاً
    #    (‏drop_surah برمز TIMING_UNDER_REPAIR، بلا مداخل) يُكتب أو يُستبدل **إن اجتاز `evidence_error` على الأصل نفسِه**
    #    — الدالّةُ التي يعيد بها الفحصُ البنيويّ حكمَه. السبب: شهودُ سجلٍّ قائمٍ حُذفت مخرجاتُهم، أو سجلٌّ غائب (‏kyat س28).
    #    ⛔ لا يُعلن جديداً ولا يغيّر إعلاناً ولا رمزاً ولا مدخلاً؛ وما لم يجتز الشروطَ كلَّها يُردّ قبل أن يُرفع شيء.
    _inh_ev = _inherited_timing_evidence(idx, prior, surahs, getattr(a, "timing_evidence_inherited", None))
    _timing_all.update(_inh_ev)
    # **أثرُ التحويل في الترويسة نفسها** — لا في رسالةٍ ولا في سجلٍّ منفصل.
    out["transform"] = {
        **({"truncatedTail": _tt} if _tt else {}),
        **({"truncatedGaps": _gaps} if _gaps else {}),
        **({"dropSurah": _inh} if _inh else {}),
        "declarations": decls,
        **({"timingRepair": _timing_all} if _timing_all else {}),
        "op": (merged_op(decls) if prior else
               ("declare_gap:" if a.declare_gap else "drop_surah:")
               + ",".join(str(n) for n in surahs)
               + ("|declare_gap:" + ",".join(str(n) for n in _keep_decl) if _keep_decl else "")),
        "fromSha256": live,
        "fromKey": a.key,
        "droppedEntries": len(dropped),
        **({"gapAyahs": len(gap_ids)} if a.declare_gap else {}),
        "reason": a.reason,
        **({"reasonUser": a.reason_user} if a.reason_user else {}),
        **({"reasonCode": a.reason_code} if a.reason_code else {}),
        "at": int(time.time() * 1000),
        "note": ("‏`refineStats` و`medTargeted` و`vad` تصف **البناء الأصلي** ولم"
                 " تُعد حسابها؛ والمعاد حسابه: المداخل وعدّ LOW ووسم الاكتمال."),
    }
    # ⛔ وكلُّ إعلانٍ وُرِّث يُعاد فحصُه بحارس الترقية نفسِه على المخرَج — لا يُحمل إعلانٌ لا يصحّ فيه.
    for _k in sorted(_tt, key=int):
        _ok, _why = promote.declared_truncated_tail(out, _k)
        if not _ok:
            raise SystemExit(f"⛔ س{_k}: إعلانُ الذيل الموروث لا يصحّ في المخرَج: {_why}")
    for _k in sorted(_gaps, key=int):
        _ok, _why = promote.declared_truncated_gaps(out, _k)
        if not _ok:
            raise SystemExit(f"⛔ س{_k}: الحجبُ الوسطيّ الموروث لا يصحّ في المخرَج: {_why}")
    _lost = sorted(set(prior) - set(out["transform"]["declarations"]), key=int)
    if _lost or any(out["transform"]["declarations"][k] != prior[k] for k in prior):
        raise SystemExit(f"⛔ إعلانٌ سابقٌ ضاع أو تبدّل في المخرَج: {_lost or 'نصّ'}")
    if len(kept) + miss["count"] != AYAH_TOTAL_OF(idx):
        raise SystemExit(f"⛔ اختلال العقد: {len(kept)} + {miss['count']} "
                         f"≠ {AYAH_TOTAL_OF(idx)}")

    raw = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    blob = gzip.compress(raw, 9)
    new_sha = hashlib.sha256(blob).hexdigest()
    riwaya = idx.get("riwaya")
    reciter = idx.get("reciterId")
    target = f"timings-staging/{riwaya}/{reciter}.{new_sha[:8]}.jz"
    per = {n: sum(1 for e in dropped if e["ayahId"].startswith(f"{n}:"))
           for n in surahs}
    print(f"من {a.key} ({live[:12]}…) · أُسقطت السور {per}: "
          f"{len(dropped)} مدخلاً")
    print(f"المداخل {len(idx['entries'])} ⇐ {len(kept)} · الغياب "
          f"{(idx.get('missing') or {}).get('count')} ⇐ {miss['count']} · "
          f"LOW {idx.get('lowCount')} ⇐ {out['lowCount']}")
    print(f"إلى {target} ({len(blob)} بايت · بصمة {new_sha[:12]}…)")
    if not a.yes:
        print("(عرضٌ فقط — أضف --yes للرفع)")
        return
    cl.put_object(Bucket=bucket, Key=target, Body=blob,
                  ContentType="application/gzip")
    got = cl.head_object(Bucket=bucket, Key=target)["ContentLength"]
    print(f"↑ رُفع · الدلو {got} · المحلّي {len(blob)} → "
          f"{'✅' if got == len(blob) else '❌'}")


SURAH_AYAHS = [
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128,
    111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73,
    54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60,
    49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11, 11, 18, 12, 12, 30, 52, 52, 44,
    28, 28, 20, 56, 40, 31, 50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30,
    20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4,
    5, 6]


def SURAH_AYAHS_OF(idx):                              # noqa: N802
    """عدّ آي السور — كوفيّ، وهو عدّ كل فهارسنا (`ayahCounting`)."""
    if idx.get("ayahCounting") not in (None, "KUFI"):
        raise SystemExit("⛔ عدٌّ غير كوفيّ — لا يُحوَّل بلا جدول عدّه")
    return SURAH_AYAHS


def AYAH_TOTAL_OF(idx):                               # noqa: N802
    """عدد آي المصحف بعدّ هذا الفهرس — لا رقمٌ مفترض."""
    return idx.get("ayahCount") or AYAHS


if __name__ == "__main__":
    main()
