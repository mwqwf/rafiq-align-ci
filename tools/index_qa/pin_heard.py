#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تثبيتُ بدء آياتٍ على **أداءٍ مسموعٍ مقيس** في تسجيلٍ فيه تكرار — أداءٌ واحدٌ متّصلٌ لكلّ آية (fixV · 2026-10-05).

    python tools/index_qa/pin_heard.py --key timings/hafs/asim.jz --sha 0da4de06 --surah 77 \\
        --run 37105755745 --pin 21:95500,22:100600,23:105300,24:114200 --reason "…" --yes

⭐ **سببُه:** تسجيلاتٌ يعيد فيها القارئُ آيةً أو مقطعاً (‏عاصم 77:21–23 تُقرأ مرّتين؛ الجليل 27:64–93
مرّتين؛ المروش 22:5 بتكرارٍ داخلها). المحاذاةُ القسريّة تفرض النصَّ مرّةً واحدةً على صوتٍ فيه مرّتان،
فتردّها حرّاسُ الثقة والمدّة (‏بحقّ)، ويبقى المنشورُ يبتلع الأداءَ الأوّل في مدخلٍ ويُصفّر جارَه (‏77:22 = 200م.ث).
والصوابُ — كما قرّر المنسّق — **أداءٌ واحدٌ متّصلٌ لكلّ آية لا اختلاق**: يبدأ المدخلُ حيث يُسمع أداءُ
الآية فعلاً، وما تكرّر قبله يبقى بلا مدخل (‏فجوةٌ بين مدخلين، لا آيةٌ على صوت غيرها).

**ما يفعله بالضبط:**
1. يقرأ خريطةَ السماع (‏`ctc_heard_map --probe`) من مخرَج التشغيلة `--run` نفسِها (‏لا من نصٍّ يكتبه المُطلِق)،
   ويشترط أن تكون لصوت السورة **نفسِه** في الفهرس: الرابطُ ذاتُه، والبصمةُ = `audioSha256` للسورة.
2. كلُّ بدءٍ في `--pin` يجب أن يقع (‏±150م.ث) على **بدءٍ مقيس** لتلك الآية: مرساتُها العامّة بجودة ≥0.5،
   أو أداءٌ لها بتشابه ≥0.7 — وإلا رُدّ. فالأداةُ **تختار** بين أداءاتٍ مسموعة ولا تُنشئ زمناً.
3. نهايةُ الآية المثبَّتة = بدءُ تاليتها؛ ونهايةُ الآية التي قبل أوّل تثبيتٍ تُقصّ إلى البدء الجديد إن تجاوزته،
   أو إلى قيمة `--trim a:ms` إن أُعطيت، وشرطُها أن تكون **حدّاً مقيساً** في الخريطة (‏بدءَ أداءٍ أو نهايتَه
   للآية نفسِها أو لتاليتها) ودون البدء المثبَّت.
4. ⛔ حُرّاسٌ قبل الرفع: البدءُ لا يتغيّر إلا للمثبَّت · الحدودُ صاعدةٌ بلا تداخل · وحكمُ `heard_gate`
   على السورة بالخريطة نفسِها سليم (‏وإلا لا معنى لرفعه) — ثمّ البوّابةُ الكاملة على المرشّح.
6. ⭐ **مسارُ شاهد Whisper الإضافيّ (`--witness-run`، 2026-11-07):** آيةٌ مرساتُها في الخريطة دون شرط الجودة
   (‏3siri س56: 68 و69 بجودة 0.25 و0.469 ووسيطُ المراسي 0.429) تُقبل **فقط** بشاهدٍ ثانٍ مستقلٍّ
   (‏Whisper float32 على نافذة الآية، من مخرَج `whisper_witness.yml`) باجتماع: تطابقُ أوّلِ كلماتِ الآية
   المرجعيّة وآخرِها كلمةً بكلمة بثقةٍ لكلّ كلمة · اتّفاقُ الشاهدين على الحدّ ≤300م.ث (‏بدءُ Whisper ومرساةُ
   CTC أو أحدُ أداءاتها أيّاً كانت جودتها) · مدّةٌ مثبَّتة 0.5–2× المتوقَّع (‏وسيطُ النظراء) · جارةٌ لا تنكمش
   دون 0.5×. ⛔ إضافيٌّ لا بديل: مسارُ CTC وعتباتُه كما هما حرفاً. والتفريغُ مرشّحٌ للتوقيت وحده:
   لا يُكتب منه نصٌّ في الفهرس، والنصُّ المرجعيُّ من `text_<الرواية>.jz` في المستودع.
5. `engineBySurah[س] = heard-pin-1` ⇒ تطلب الترقيةُ **إحصاءً صوتيّاً شاملاً** (‏Whisper، شاهدٌ مستقلّ عن
   خريطة CTC) لكلّ آيةٍ في السورة، فوق الملوح الأربعة والمطالع و`heard_gate` (‏بخريطةٍ تُقاس من جديد).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import math
import subprocess
import sys
import time
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                 # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heard_gate                                                    # noqa: E402
import index_fields                                                  # noqa: E402

REPO = "mwqwf/rafiq-align-ci"
ENGINE = "heard-pin-1"
SNAP_MS = 150
MIN_ANCHOR_Q = heard_gate.MIN_Q
MIN_OCC_SIM = heard_gate.REPEAT_SIM


def _key(aid):
    s, a = str(aid).split(":")
    return int(s), int(a)


# ⭐ (‏طلب توريث drop_ayahs · 2026-11-10) نُقلتا حرفاً إلى الوحدة المشتركة `declarations.py` (‏مع drop_surah وdrop_ayahs).
from declarations import declared_absent, inherit_declaration            # noqa: E402,F401


PARTIAL_MARGIN_MS = 1000   # (‏#105) لا يُستعمل من خريطةٍ جزئيّةٍ إلا ما يبدأ بعد بدء نافذتها بهذا القدر على الأقلّ


def preserve_gap_declarations(idx, out):
    """يحفظ دليل الحجب الوسطي حرفاً أو يرفض الأصل ناقص الدليل قبل أي رفع.

    يعاد حارس promote الحالي على الأصل والمخرج دون تغيير حد أو مدخل.
    """
    import copy
    import promote
    from declarations import prior_declarations
    from stage_transform import inherit_truncated_gaps
    gaps = []
    for s in range(1, 115):
        have = {int(e["ayahId"].split(":")[1]) for e in idx.get("entries", [])
                if e["ayahId"].split(":")[0] == str(s)}
        if have and set(range(min(have), max(have) + 1)) - have:
            gaps.append(s)
    if not gaps:
        return
    for s in gaps:
        ok, why = promote.declared_truncated_gaps(idx, s)
        if not ok:
            raise SystemExit(f"⛔ حجب وسطي موروث بلا دليل صالح في س{s}: {why}")
    # المساعد المشترك يحفظ أيضاً witnessedAbsent/version ويفحص أن ادعاءاته
    # ضمن absent. لا تُعاد سورة هنا: pin لا يضيف مداخل الآيات الغائبة.
    parent = copy.deepcopy(idx)
    parent["transform"]["declarations"] = prior_declarations(parent)
    inherit_truncated_gaps(parent, out, realigned=[])



def preserve_tail_declarations(idx, out):
    """يُورِّث إعلانَ **الذيل المبتور** المعلَن في الأصل (‏`declare_gap:س` مع `truncatedTail[س]` وسجلّه) إلى المخرَج، أو يردّ.

    ⛔ العطبُ المقيس (‏akri_qalun.d40230b1 · 2026-12-14): `op` يُبنى هنا `heard_pin:س` فيُحمل الحجبُ الوسطيّ وحده
    (‏`preserve_gap_declarations`)، فضاع `declare_gap:24` وبقي `truncatedTail["24"]`، فردّ حارسُ البتر الترقيةَ لسورةٍ معلَنةِ
    الذيل في المنشور نفسِه. فيُستدعى `stage_transform.inherit_truncated_tail` نفسُه (‏التثبيتُ لا يعيد محاذاة سورة):
    لا يُحمل إلا ما يجتاز فيه الأصلُ `promote.declared_truncated_tail`، ويُشترط أن يجتازه المخرَجُ وإلا رُدّ — لا يُرخي شيئاً."""
    from stage_transform import inherit_truncated_tail
    return inherit_truncated_tail(idx, out, [])


def usable_map(hmap):
    """(خريطةٌ صالحةٌ للتثبيت، حدُّها الأدنى أو None). الخريطةُ الكاملةُ كما هي حرفاً. والجزئيّة (‏`windowStartMs`)
    تُبقي من كلّ آيةٍ مِرساتَها وأداءاتِها التي تبدأ عند (‏البدء + PARTIAL_MARGIN_MS) أو بعده وحدها، ويُحذف الحقلُ من
    النسخة بعد التصفية (‏فما بقي مقيسٌ داخل النافذة)."""
    ws = hmap.get(heard_gate.PARTIAL_KEY) if isinstance(hmap, dict) else None
    if not ws:
        return hmap, None
    lo = int(ws) + PARTIAL_MARGIN_MS
    out = {k: v for k, v in hmap.items() if k != heard_gate.PARTIAL_KEY}
    hm = {}
    for a, rec in (hmap.get("heardMap") or {}).items():
        r = dict(rec)
        if r.get("anchorMs") and int(r["anchorMs"][0]) < lo:
            r.update(anchorMs=None, anchorQuality=None, windowAnchorMs=None, anchorStartEvidence=None)
        r["occurrences"] = [o for o in (r.get("occurrences") or []) if int(o[0]) >= lo]
        if r.get("heardMs") and int(r["heardMs"][0]) < lo:
            r["heardMs"] = None
        hm[a] = r
    out["heardMap"] = hm
    return out, lo


def parse_pairs(txt):
    out = {}
    for part in (txt or "").replace("،", ",").split(","):
        if part.strip():
            a, ms = part.split(":")
            out[int(a)] = int(ms)
    return out


def measured_starts(hmap, ayah):
    """البدءاتُ المقيسة للآية: [(بدء، نهاية، مصدر)]."""
    rec = (hmap.get("heardMap") or {}).get(str(ayah)) or {}
    out = []
    am, q = rec.get("anchorMs"), rec.get("anchorQuality")
    if am and q is not None and float(q) >= MIN_ANCHOR_Q:
        out.append((int(am[0]), int(am[1]), f"مرساة {q}"))
    for o in rec.get("occurrences") or []:
        if float(o[2]) >= MIN_OCC_SIM:
            out.append((int(o[0]), int(o[1]), f"أداء {o[2]}"))
    return out


def measured_bounds(hmap, ayahs):
    """كلُّ حدٍّ مقيسٍ (بدءٌ أو نهاية) لآياتٍ مسمّاة — من المراسي والأداءات بلا شرط جودة."""
    out = set()
    for a in ayahs:
        rec = (hmap.get("heardMap") or {}).get(str(a)) or {}
        if rec.get("anchorMs"):
            out |= {int(x) for x in rec["anchorMs"][:2]}
        for o in rec.get("occurrences") or []:
            out |= {int(o[0]), int(o[1])}
    return out


# ───────────── شاهد Whisper الإضافيّ (‏2026-11-07) ─────────────
W_K = 3                  # عددُ كلماتِ الطرف (‏أوّلُ الآية وآخرُها) المطلوبُ تطابقُها كلمةً بكلمة
# ⭐ عتبتا الثقة **اختياريّتان بالحذر لا بالقياس** (‏لا يوجد في المستودع تفريغُ float32 مقيسٌ لمعايرتهما):
#    كلمةٌ بين 0.3 و0.5 تُرى عند Whisper في تلاوةٍ سليمةٍ نادراً، وتكثُر في الكلمة المُهلوَسة أو المبتورة،
#    فالأدنى 0.5 لكلّ كلمةٍ طرفيّة. والمتوسّطُ 0.7 على الكلمات الستّ يمنع أن تنجو آيةٌ بكلمةٍ جيّدةٍ
#    وخمسٍ على الحدّ. والتشدّدُ هنا يردّ ولا يقبل خطأً — ويُرخى بعد قياسِ أوّل تشغيلتين لا قبله.
W_MIN_WORD_P = 0.5
W_MEAN_WORD_P = 0.7
W_AGREE_MS = 300         # أقصى فرقٍ بين بدء Whisper ومرساةِ/أداءِ CTC للآية نفسِها
W_DUR_LO, W_DUR_HI = 0.5, 2.0     # مدّةُ الآية المثبَّتة نسبةً إلى المتوقَّع (‏وسيطِ النظراء بعد معايرة الوتيرة)
W_NEIGHBOUR_MIN = 0.5    # الجارةُ السابقة لا تنكمش دون هذه النسبة من مدّتها في الأصل
W_LEN_LO, W_LEN_HI = 0.7, 1.3     # عددُ كلمات Whisper بين الطرفين نسبةً إلى كلمات الآية المرجعيّة
W_MODELS = ("small", "medium", "large-v3", "tarteel")   # large-v3 شاهدٌ أقوى (‏أمر القائد 2026-11-11)؛ والحرّاسُ كلُّها كما هي
# ⭐ المسارُ المشابه (‏قرار خيط 2.0 · 2026-11-07، لدورة saad وحدها، خلف `--witness-fuzzy` المطفأ افتراضاً):
#    Whisper يُخطئ حرفاً في كلمةٍ طرفيّة («يعقرون» لـ«يعقلون») فيردّ التطابقُ التامّ آيةً سليمة. فيُقبل بدلَه تشابهُ
#    حروف الكلمات الطرفيّة بعد التطبيع ≥ W_FUZZ_SIM (‏أوّلُها وآخرُها معاً)، بقيدٍ معوِّض: عددُ كلمات Whisper من
#    كلمة البدء إلى كلمة الختام ضمن ±20٪ من كلمات الآية (‏أضيقُ من ±30٪ في التامّ) فلا تنجو آيةٌ مدموجةٌ أو مبتورة.
#    والثقةُ والاتّفاقُ ≤300م.ث والمدّةُ والجارةُ كما هي حرفاً، ومسارُ CTC لا يُمسّ.
W_FUZZ_SIM = 0.8
W_FUZZ_LEN_LO, W_FUZZ_LEN_HI = 0.8, 1.2
# ⭐ م1 — الشاهدُ الزمنيّ (‏أمر المالك 2026-11-25 20:18 · `--timing-witness-run`، مخرَجُ `timing_witness.yml`):
#    طابعُ Whisper الزمنيّ غيرُ دقيق (‏large-v3 أبكرُ من medium بوسيطٍ 380م.ث، ويختلفان >300 في 67٪ من الكلمات)، فيُردّ
#    به كثيرٌ من الآيات السليمة. فإن **اجتاز Whisper شروطَ السماع كلَّها** (‏الطرفان والثقة وعددُ الكلمات) وخالف طابعُه CTC،
#    جاز بدلَ طابعه بدءٌ زمنيٌّ يتّفق عليه محاذيان مستقلّان بالاصطلاح الصوتيّ نفسِه لخرائط CTC (‏MMS_FA وQWA) ضمن
#    TW_CONS_MS، ثمّ يُقارَن بـCTC **بالعتبة W_AGREE_MS نفسِها** ويُعتمد بدءُ CTC كما كان. ويُلزم أن يقع رأسُ الآية الذي سمعه
#    Whisper ضمن TW_LOCATE_MS (‏= تسامح heard_gate) من البدء الزمنيّ كي تكون الهويّةُ والتوقيتُ للموضع نفسِه.
#    ⛔ إضافيٌّ لا بديل: المسارُ القديم يُجرَّب أوّلاً حرفاً؛ ولا شاهدَ زمنيَّ بمحاذٍ واحد؛ ولا يُقبل من غير بصمة الصوت نفسِها.
#    الظلّ: /workspace/mushafak-index/PROGRESS.md (‏2026-11-25، م1).
TW_CONS_MS = 150
TW_LOCATE_MS = 1500
TW_TOOL = "mms_fa+qwa"
_REPO_ROOT = HERE.parent.parent


def all_starts(hmap, ayah):
    """كلُّ بدءٍ مسموعٍ للآية **أيّاً كانت جودتُه**: مرساتُها وأداءاتُها — قاعدةُ اتّفاق الشاهدين لا قاعدةُ التثبيت العاديّ."""
    rec = (hmap.get("heardMap") or {}).get(str(ayah)) or {}
    out = []
    if rec.get("anchorMs"):
        out.append(int(rec["anchorMs"][0]))
    out += [int(o[0]) for o in rec.get("occurrences") or []]
    return out


def ref_words_for(riwaya, surah, ayah):
    """كلماتُ الآية المرجعيّة مطبَّعةً من نصّ المصحف الموثَّق في المستودع (‏`text_<الرواية>.jz`) — لا من التفريغ."""
    sys.path.insert(0, str(_REPO_ROOT / "tools" / "alignment"))
    from common import load_index, load_text, norm, surah_slice          # noqa: PLC0415
    start, _end, info = surah_slice(load_index(), surah)
    if not 1 <= ayah <= int(info["ayahs"]):
        raise SystemExit(f"⛔ {surah}:{ayah} خارج السورة")
    return norm(load_text(riwaya)[start + ayah - 1]).split()


def _norm_words(words):
    """يحوّل كلماتِ Whisper إلى رموزٍ مطبَّعة [(رمز، بدء، ثقة)]؛ الكلمةُ التي تتشظّى ترثها ثقتُها وبدؤها."""
    sys.path.insert(0, str(_REPO_ROOT / "tools" / "alignment"))
    from common import norm                                              # noqa: PLC0415
    out = []
    for w in words or []:
        for t in norm(str(w.get("w", ""))).split():
            out.append((t, int(w["s"]), float(w["p"])))
    return out


def _ortho_norm_words(text):
    """تكافؤ الرسم المعتمد في بوّابة المتنازَع: ٰ/ء/ٱ ← ا قبل `common.norm`، بلا عتبةٍ ولا إدراج ألفٍ غائبة."""
    import heard_gate as HG                                              # noqa: PLC0415
    return HG.disputed_norm_words(text)


def check_witness(wit, surah, hmap, want_sha):
    """يتحقّق من أنّ الشاهدَ لصوت السورة نفسِه ومن نموذجٍ مسموح — وإلا SystemExit."""
    if not isinstance(wit, dict) or int(wit.get("surah") or 0) != surah:
        raise SystemExit(f"⛔ شاهدُ Whisper لسورة {wit.get('surah') if isinstance(wit, dict) else '؟'} لا {surah}")
    if not want_sha:
        raise SystemExit("⛔ لا audioSha256 للسورة في الفهرس — لا يُقبل شاهدٌ بلا بصمةٍ يُقابَل بها")
    for nm, v in (("الخريطة", hmap.get("sha256")), ("الفهرس", want_sha)):
        if wit.get("sha256") != v:
            raise SystemExit(f"⛔ بصمةُ صوت الشاهد {str(wit.get('sha256'))[:8]} غيرُ بصمة {nm} {str(v)[:8]}")
    if wit.get("fileRef") != hmap.get("fileRef"):
        raise SystemExit(f"⛔ الشاهدُ سُمع من {wit.get('fileRef')} والخريطةُ من {hmap.get('fileRef')}")
    if wit.get("model") not in W_MODELS or wit.get("computeType") != "float32":
        raise SystemExit(f"⛔ الشاهدُ يلزمه {W_MODELS} بـfloat32 (‏وجد {wit.get('model')}/{wit.get('computeType')})")


def check_timing_witness(tw, surah, hmap, want_sha):
    """كـ`check_witness` للشاهد الزمنيّ: السورةُ نفسُها وبصمةُ الصوت = بصمةُ الخريطة = بصمةُ الفهرس، والمصدرُ نفسُه."""
    if not isinstance(tw, dict) or int(tw.get("surah") or 0) != surah:
        raise SystemExit(f"⛔ الشاهدُ الزمنيّ لسورة {tw.get('surah') if isinstance(tw, dict) else '؟'} لا {surah}")
    if not want_sha:
        raise SystemExit("⛔ لا audioSha256 للسورة في الفهرس — لا يُقبل شاهدٌ زمنيٌّ بلا بصمة")
    for nm, v in (("الخريطة", hmap.get("sha256")), ("الفهرس", want_sha)):
        if tw.get("sha256") != v:
            raise SystemExit(f"⛔ بصمةُ صوت الشاهد الزمنيّ {str(tw.get('sha256'))[:8]} غيرُ بصمة {nm} {str(v)[:8]}")
    if tw.get("fileRef") != hmap.get("fileRef"):
        raise SystemExit(f"⛔ الشاهدُ الزمنيّ من {tw.get('fileRef')} والخريطةُ من {hmap.get('fileRef')}")
    if tw.get("tool") != TW_TOOL:
        raise SystemExit(f"⛔ الشاهدُ الزمنيّ يلزمه {TW_TOOL} (‏وجد {tw.get('tool')})")


def timing_onset(tw, ayah):
    """البدءُ الزمنيّ للآية = متوسّطُ MMS وQWA إن اتّفقا ضمن TW_CONS_MS، وإلا None (‏لا شاهدَ بمحاذٍ واحد)."""
    rec = ((tw or {}).get("ayahs") or {}).get(str(ayah)) or {}
    m, q = rec.get("mms"), rec.get("qwa")
    if m is None or q is None or abs(int(m) - int(q)) > TW_CONS_MS:
        return None
    return (int(m) + int(q)) / 2


def _sim(a, b):
    """تشابهُ حروف سلسلتين مطبَّعتين (‏difflib) بين 0 و1."""
    import difflib                                                       # noqa: PLC0415
    return difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()


def whisper_check(wit, hmap, surah, ayah, ref, fuzzy=False, timing=None):
    """كـ`_whisper_check` بالتطابق التامّ؛ فإن ردّ و`fuzzy` فالمسارُ المشابه (‏W_FUZZ_*) — ويُعلَّم تفصيلُه بـ«~»."""
    c, info = _whisper_check(wit, hmap, surah, ayah, ref, fuzzy=False, timing=timing)
    if c is not None or not fuzzy:
        return c, info
    c2, info2 = _whisper_check(wit, hmap, surah, ayah, ref, fuzzy=True, timing=timing)
    if c2 is None:
        return None, f"{info} · والمشابه: {info2}"
    return c2, "~" + info2


def _whisper_check(wit, hmap, surah, ayah, ref, fuzzy=False, timing=None):
    """يُرجع (بدءُ CTC المعتمَد، تفصيل) إن اجتاز الشاهدُ **كلَّ** شروط الآية، وإلا يُرجع (None، سببَ الردّ).

    الشروط: تطابقُ أوّل W_K كلمةً بكلمة وآخرِ W_K (بعد التطبيع) · ثقةٌ لكلّ كلمةٍ طرفيّة ومتوسّطُها ·
    عددُ الكلمات بين الطرفين قريبٌ من المرجع · بدءُ Whisper يوافق CTC ضمن W_AGREE_MS.
    (‏المدّةُ والجارةُ تُفحصان في `pin` بعد حساب الحدود النهائيّة.)"""
    rec = (wit.get("ayahs") or {}).get(str(ayah))
    if not rec:
        return None, "لا تفريغَ لهذه الآية في الشاهد"
    if wit.get("model") == "tarteel" and int(ayah) == 1:
        return None, "شاهدُ tarteel لا يُقبل لمطلع السورة (‏ظلّ 20261127: المطالع 2/30 دون large-v3 4/30)"
    if not ref:
        return None, "لا نصَّ مرجعيَّ للآية"
    toks = _norm_words(rec.get("words"))
    k, n = min(W_K, len(ref)), len(ref)
    head, tail = ref[:k], ref[-k:]
    ctc = all_starts(hmap, ayah)
    if not ctc:
        return None, "لا مرساةَ CTC ولا أداءَ للآية يُقارَن به"
    why = "أوّلُ كلماتِ الآية لا يطابق تفريغَ النافذة"
    best = None
    def same(got, want):
        return _sim(got, want) >= W_FUZZ_SIM if fuzzy else got == want
    lo, hi = ((max(k, math.ceil(W_FUZZ_LEN_LO * n)), math.floor(W_FUZZ_LEN_HI * n)) if fuzzy
              else (max(k, int(W_LEN_LO * n)), int(W_LEN_HI * n) + 1))
    for i in range(len(toks) - k + 1):
        if not same([t[0] for t in toks[i:i + k]], head):
            continue
        ends = [j for j in range(i + k - 1, len(toks)) if same([t[0] for t in toks[j - k + 1:j + 1]], tail)]
        ends = [j for j in ends if lo <= j - i + 1 <= hi]
        if not ends:
            why = "آخرُ كلماتِ الآية لا يطابق التفريغ أو عددُ كلماته خارج المدى"
            continue
        j = min(ends, key=lambda e: abs((e - i + 1) - n))
        edge = toks[i:i + k] + toks[j - k + 1:j + 1]
        low = min(t[2] for t in edge)
        mean = sum(t[2] for t in edge) / len(edge)
        if low < W_MIN_WORD_P or mean < W_MEAN_WORD_P:
            why = f"ثقةُ الكلمات الطرفيّة دون العتبة (أدناها {low:.2f}، متوسّطُها {mean:.2f})"
            continue
        ws = toks[i][1]
        c = min(ctc, key=lambda x: abs(x - ws))
        src = "whisper"
        if abs(c - ws) > W_AGREE_MS:
            why = f"الشاهدان يتعارضان: Whisper {ws} وأقربُ بدءٍ لـCTC {c} (>{W_AGREE_MS}م.ث)"
            t = timing_onset(timing, ayah) if timing is not None else None
            if t is None:
                if timing is not None:
                    why += " · ولا بدءَ زمنيَّ متّفقاً عليه (‏MMS∧QWA)"
                continue
            if abs(t - ws) > TW_LOCATE_MS:
                why += f" · ورأسُ Whisper {ws} بعيدٌ عن البدء الزمنيّ {t:.0f} (>{TW_LOCATE_MS}م.ث)"
                continue
            c = min(ctc, key=lambda x: abs(x - t))
            if abs(c - t) > W_AGREE_MS:
                why += f" · والبدءُ الزمنيّ {t:.0f} يخالف أقربَ CTC {c} (>{W_AGREE_MS}م.ث)"
                continue
            ws, src = int(round(t)), "mms∧qwa"
        if best is None or abs(c - ws) < best[2]:
            best = (c, ws, abs(c - ws), low, mean, src)
    if best is None:
        return None, why
    return best[0], f"{best[5]} {best[1]} · CTC {best[0]} · أدنى ثقة {best[3]:.2f} · متوسّطها {best[4]:.2f}"


# ───────────── حدُّ القصّ من شاهدَي Whisper (‏2026-11-10 · الكردي 55:29/30 · مسودّة لا تُدمج) ─────────────
# ⭐ `--trim` كان لا يقبل إلا حدّاً في `measured_bounds`، وحالةُ 55:29/30 لا حدَّ مقيساً فيها بين نهاية «شأنٍ»
#    وبدء الأداء الأوّل لـ«فبأي»: أداءُ CTC السماعيّ لـ29 ينتهي 183585 (‏قبل «شأنٍ» نفسِها) ومرساتُه القسريّة
#    تنتهي 187988 (‏داخل «فبأي»). فيُقبل حدٌّ غيرُ مقيسٍ بـCTC **بشروطٍ كلّها مجتمعةً ولا يُرخى منها شيء**:
#    1) شاهدان على الأقلّ من تشغيلتَين متمايزتَين، وكلُّ شاهدٍ يُمرَّر يجب أن يجتاز (‏لا انتقاءَ لشاهدٍ موافق)؛
#    2) بصمةُ كلّ شاهدٍ = بصمةُ الفهرس = بصمةُ الخريطة، ومن float32 بنموذجٍ مسموح (‏`check_witness`)؛
#    3) في التفريغ: آخرُ W_K كلماتٍ من الآية السابقة **متّصلةً** بأوّل W_K من التالية، كلمةً بكلمةٍ بعد التطبيع —
#       فآخرُ كلمةٍ للسابقة مسموعةٌ قبل الحدّ (‏لا تُقطع)، والحدُّ بدءُ أوّل كلمةٍ للتالية في **أوّل** أداءٍ لها؛
#    4) ثقةُ كلّ كلمةٍ من الستّ ≥ W_MIN_WORD_P ومتوسّطُها ≥ W_MEAN_WORD_P، ولا كلمةَ منها ملصوقةٌ بطرف النافذة
#       (‏Whisper يُلصق أوّلَ كلمةٍ ببدء النافذة فلا يُعدّ بدؤها قياساً)؛
#    5) الشاهدان يتّفقان على الحدّ ضمن W_AGREE_MS، والقيمةُ المطلوبة ضمن SNAP_MS من كلٍّ منهما،
#       ويُعتمد **أبكرُهما** (‏فلا يدخل صوتُ التالية في السابقة)؛
#    6) الحدُّ بعد آخر نهايةِ أداءٍ سماعيٍّ مقيسٍ للسابقة (‏occurrences) وقبل التثبيت التالي.
W_TRIM_MIN_WITNESSES = 2


def _junction(wit, ref_prev, ref_next):
    """يبحث في نوافذ الشاهد عن أوّل موضعٍ تتّصل فيه خاتمةُ السابقة بمطلع التالية؛ يُرجع (الحدّ، تفصيل) أو (None، سبب)."""
    # ⭐ التطبيع الإملائيّ نفسه المعتمد في `disputed_norm_words` (ٰ←ا) على الطرفين:
    #    `common.norm` كان يحذف الألف الخنجريّة في مرجع حفص وورش (`الغَٰبرين`→`الغبرين`) بينما Whisper يكتب `الغابرين`.
    #    لا عتبة تُغيَّر، ولا تُصنع ألفٌ لم تكن خنجريّة (`قال`≠`قل`، `فانجينا`≠`فانجيناه`).
    prev_o = [w for tok in (ref_prev or []) for w in _ortho_norm_words(tok)]
    next_o = [w for tok in (ref_next or []) for w in _ortho_norm_words(tok)]
    k = min(W_K, len(prev_o), len(next_o))
    tail, head = prev_o[-k:], next_o[:k]
    why = "لا موضعَ في التفريغ تتّصل فيه آخرُ كلمات السابقة بأوّل كلمات التالية"
    found = []
    for ay, rec in sorted((wit.get("ayahs") or {}).items(), key=lambda kv: int(kv[0])):
        win = rec.get("windowMs") or [None, None]
        raw = []
        for w in rec.get("words") or []:
            toks = _ortho_norm_words(str(w.get("w", "")))
            for t in toks:
                raw.append((t, int(w["s"]), int(w.get("e", w["s"])), float(w["p"])))
        for i in range(k, len(raw) - k + 1):
            if [x[0] for x in raw[i - k:i]] != tail or [x[0] for x in raw[i:i + k]] != head:
                continue
            edge = raw[i - k:i + k]
            if win[0] is not None and any(x[1] <= int(win[0]) for x in edge):
                why = f"كلمةٌ طرفيّةٌ ملصوقةٌ ببدء النافذة {win[0]} (‏بدؤها ليس قياساً)"
                continue
            if win[1] is not None and any(x[2] >= int(win[1]) for x in edge):
                why = f"كلمةٌ طرفيّةٌ ملصوقةٌ بنهاية النافذة {win[1]}"
                continue
            low = min(x[3] for x in edge)
            mean = sum(x[3] for x in edge) / len(edge)
            if low < W_MIN_WORD_P or mean < W_MEAN_WORD_P:
                why = f"ثقةُ الكلمات عند الحدّ دون العتبة (أدناها {low:.2f}، متوسّطُها {mean:.2f})"
                continue
            found.append((raw[i][1], raw[i - 1][2], low, mean, ay))
            break
    if not found:
        return None, why
    b = min(found)
    return b[0], {"boundaryMs": b[0], "prevLastWordEndMs": b[1], "minP": round(b[2], 4),
                  "meanP": round(b[3], 4), "window": b[4]}


def trim_from_witnesses(wits, hmap, surah, ayah, want_ms, ref_prev, ref_next, next_start, want_sha, prev_start=None):
    """حدُّ قصّ `ayah` من شاهدَي Whisper أو SystemExit بالسبب. `wits` = {تشغيلة: شاهد}."""
    if len(wits) < W_TRIM_MIN_WITNESSES:
        raise SystemExit(f"⛔ حدُّ القصّ من Whisper يلزمه {W_TRIM_MIN_WITNESSES} شاهدان من تشغيلتَين (‏وجد {len(wits)})")
    got = {}
    for run, w in sorted(wits.items()):
        check_witness(w, surah, hmap, want_sha)
        b, info = _junction(w, ref_prev, ref_next)
        if b is None:
            raise SystemExit(f"⛔ قصُّ {surah}:{ayah}: الشاهد {run} لا يُثبت الحدّ — {info}")
        got[run] = info
    bs = sorted(v["boundaryMs"] for v in got.values())
    if bs[-1] - bs[0] > W_AGREE_MS:
        raise SystemExit(f"⛔ قصُّ {surah}:{ayah}: الشاهدان يختلفان في الحدّ {bs} (>{W_AGREE_MS}م.ث)")
    far = [b for b in bs if abs(b - want_ms) > SNAP_MS]
    if far:
        raise SystemExit(f"⛔ قصُّ {surah}:{ayah} إلى {want_ms} بعيدٌ عن حدّ الشاهدَين {bs} (>{SNAP_MS}م.ث)")
    b = bs[0]
    rec = (hmap.get("heardMap") or {}).get(str(ayah)) or {}
    # أداءُ السابقة المقصود هو الذي يبدأ عند بدء مدخلها أو بعده وقبل الحدّ (‏لا تكرارُها بعد الحدّ)
    lo = -1 if prev_start is None else int(prev_start) - SNAP_MS
    occ_end = max([int(o[1]) for o in rec.get("occurrences") or [] if lo <= int(o[0]) < b], default=None)
    if occ_end is None:
        raise SystemExit(f"⛔ قصُّ {surah}:{ayah}: لا أداءَ سماعيّاً مقيساً للسابقة يُحدّ به")
    if not occ_end <= b < int(next_start):
        raise SystemExit(f"⛔ قصُّ {surah}:{ayah} إلى {b} خارج ({occ_end}، {next_start}): "
                         "بين آخر نهايةِ أداءٍ مقيسٍ للسابقة والتثبيت التالي")
    return b, {"ms": b, "witnesses": got, "prevHeardEndMs": occ_end, "nextPinMs": int(next_start)}


# ───────────── مطلعُ الحروف المقطّعة: «حدٌّ بلا قياسٍ للحروف» (‏قرار القائد 2026-11-10 · خيار أ) ─────────────
# ⭐ Whisper لا يكتب أسماءَ الحروف (‏«حميم» · «قاسم» · «موسيقى» في شواهد الكردي وa_ahmed وmhsny الحقيقيّة)، والشاهدان
#    إن سمعاها اختلفا 600–1000م.ث، فبدءُ الحروف **لا يُقاس**. والمقيسُ بدءُ الآية الثانية (‏CTC + Whisper). فالقاعدة:
#    ١) السورةُ من قائمةٍ **مشتقّةٍ من نصّ المصحف الموثَّق للرواية** (‏`letters_opener_surahs`) لا مكتوبةٍ باليد:
#       آيتُها الأولى كلمةٌ واحدةٌ من حروف الفواتح الأربعة عشر عليها مدٌّ لازمٌ (‏ٓ) على حرفٍ غير الألف، أو حرفان وحدهما
#       بلا ألفٍ ولا سكون (‏«طه»: لا مدَّ لازمَ فيها، و«ما»/«لم» ليستا منها)؛ و**تُستثنى** كلُّ سورةٍ آيتُها الثانية حروفٌ أيضاً (‏42:2 «عسق»: تثبيتُ الثانية فيها غيرُ مقيس)؛
#    ٢) تُثبَّت الآيةُ الثانية بالمسار المقيس (‏CTC) **ويشهد لها شاهدان** محمَّلان من مصدرهما (‏`load_witness`):
#       أوّلُ W_K كلماتٍ منها كلمةً بكلمة، بالثقة (‏W_MIN_WORD_P/W_MEAN_WORD_P)، بلا التصاقٍ بطرف النافذة، وبدؤها ضمن
#       W_AGREE_MS من التثبيت؛
#    ٣) يُمَدّ بدءُ الآية الأولى **إلى الوراء وحده** إلى أبكر: بدئها المنشور، وأبكرِ كلمةٍ مسموعةٍ قبل مطلع الثانية في
#       الشاهدين (‏بعد البسملة إن سُمعت، وبلا كلمةٍ ملصوقةٍ ببدء النافذة) — فلا يُقصّ من الحروف شيء؛ ونهايتُها بدءُ الثانية؛
#    ٤) لا يُمَدّ قبل بدء الملفّ (‏0)، ولا أبعدَ من OPENER_MAX_EXTEND_MS قبل بدئها المنشور، وإلا رُدّت السورة؛
#    ٥) الدليلُ في `transform.openerLetters` وسطرٌ في `pins`؛ و`openers.yml` و`lateConfirmed` يُشغَّلان على المرشّح كما هو.
OPENER_VERSION = "opener-letters-1"
OPENER_MAX_EXTEND_MS = 3000
OPENER_MIN_WITNESSES = 2
_MUQ_LETTERS = frozenset("المصركهيعطسحقن")
_MUQ_MADDA = re.compile("[لمصركهيعطسحقن][\u064b-\u0652\u0670\u06df-\u06ed\u065c]*\u0653")
_BASMALA = ("بسم", "الله", "الرحمن", "الرحيم")


def is_letters_ayah(raw):
    """آيةٌ هي حروفٌ مقطّعةٌ وحدها في نصّ المصحف (‏انظر الشرط ١)."""
    sys.path.insert(0, str(_REPO_ROOT / "tools" / "alignment"))
    from common import norm                                              # noqa: PLC0415
    w = norm(str(raw or "")).split()
    return (len(w) == 1 and set(w[0]) <= _MUQ_LETTERS
            and (bool(_MUQ_MADDA.search(str(raw)))
                 or (len(w[0]) == 2 and "ا" not in w[0] and "\u0652" not in str(raw))))


def letters_opener_surahs(riwaya):
    """السورُ التي آيتُها الأولى حروفٌ وحدها والثانيةُ ليست حروفاً — من `text_<الرواية>.jz` نفسِه."""
    sys.path.insert(0, str(_REPO_ROOT / "tools" / "alignment"))
    from common import load_index, load_text, surah_slice                # noqa: PLC0415
    text, index = load_text(riwaya or "hafs"), load_index()
    out = []
    for s in range(1, 115):
        start, _end, info = surah_slice(index, s)
        if int(info["ayahs"]) >= 2 and is_letters_ayah(text[start]) and not is_letters_ayah(text[start + 1]):
            out.append(s)
    return out


def _opener_witness(wit, head2, pin2):
    """(تفصيلٌ، None) أو (None، سبب): مطلعُ الثانية عند `pin2` وأبكرُ كلمةٍ قبله (‏بعد البسملة · بلا التصاق)."""
    k = len(head2)
    why = "لا يُسمع مطلعُ الآية الثانية كلمةً بكلمة"
    for ay, rec in sorted((wit.get("ayahs") or {}).items(), key=lambda kv: int(kv[0])):
        win = rec.get("windowMs") or [None, None]
        raw = []
        for w in rec.get("words") or []:
            # ⭐ المقارِنُ الإملائيُّ الضيّق نفسُه في #101 (‏ٰ ء ٱ ← ا): «الكتاب» (‏Whisper) = «ٱلْكِتَٰبِ» (‏المصحف)
            for t in heard_gate.disputed_norm_words(str(w.get("w", ""))):
                raw.append((t, int(w["s"]), int(w.get("e", w["s"])), float(w["p"])))
        for i in range(len(raw) - k + 1):
            if [x[0] for x in raw[i:i + k]] != head2:
                continue
            edge = raw[i:i + k]
            if win[0] is not None and any(x[1] <= int(win[0]) for x in edge):
                why = f"مطلعُ الثانية ملصوقٌ ببدء النافذة {win[0]}"
                continue
            if win[1] is not None and any(x[2] >= int(win[1]) for x in edge):
                why = f"مطلعُ الثانية ملصوقٌ بنهاية النافذة {win[1]}"
                continue
            low = min(x[3] for x in edge)
            mean = sum(x[3] for x in edge) / len(edge)
            if low < W_MIN_WORD_P or mean < W_MEAN_WORD_P:
                why = f"ثقةُ مطلع الثانية دون العتبة (أدناها {low:.2f}، متوسّطُها {mean:.2f})"
                continue
            if abs(raw[i][1] - int(pin2)) > W_AGREE_MS:
                why = f"مطلعُ الثانية عند Whisper {raw[i][1]} بعيدٌ عن التثبيت {pin2} (>{W_AGREE_MS}م.ث)"
                continue
            before = raw[:i]
            cut = max([j for j, x in enumerate(before) if x[0] in _BASMALA], default=-1)
            pre = [x for x in before[cut + 1:]
                   if re.search("[\u0621-\u064a]", x[0]) and (win[0] is None or x[1] > int(win[0]))]
            return {"window": ay, "ayah2HeadMs": raw[i][1], "minP": round(low, 4), "meanP": round(mean, 4),
                    "lettersWords": [[x[0], x[1], round(x[3], 4)] for x in pre],
                    "earliestMs": min((x[1] for x in pre), default=None)}, None
    return None, why


# ⭐ م3 (‏أمر المالك 2026-11-26 · ظلّ shadow2/m3.py): بدءُ الآية الثانية بعد فاتحة الحروف = نهايةُ السكتة التي تسبق أوّل كلمةٍ منها
#    بقياس QWA (‏ثقةٌ ≥0.9)، **لحفص وحده** (‏لم يُنتج قالونَ ولا ورشاً)، ويشترط أيضاً |MMS−B|≤150م.ث. يحلّ محلّ شاهدَي Whisper
#    في سماع الثانية فقط؛ أمّا تثبيتُها فبالمسار المقيس (‏CTC ≤SNAP_MS) ويُقارَن بـB بعتبة W_AGREE_MS، والحارسُ كما هو.
OPENER_TW_CONF = 0.9
OPENER_TW_MMS_MS = 150


def opener_timing_b(tw, riwaya, surah, ayah=2):
    """(B، تفصيل) أو SystemExit بالسبب — شروط م3."""
    if (riwaya or "hafs") != "hafs":
        raise SystemExit(f"⛔ م3 لحفص وحده (‏الرواية {riwaya})")
    rec = ((tw or {}).get("ayahs") or {}).get(str(ayah)) or {}
    q, c, m, p = rec.get("qwa"), rec.get("qwaConf"), rec.get("mms"), rec.get("pause")
    if q is None or c is None or float(c) < OPENER_TW_CONF:
        raise SystemExit(f"⛔ م3 {surah}:{ayah}: ثقةُ QWA {c} دون {OPENER_TW_CONF}")
    if not p or len(p) != 2:
        raise SystemExit(f"⛔ م3 {surah}:{ayah}: لا سكتةَ قبل أوّل كلمةٍ منها")
    b = int(p[1])
    if m is None or abs(int(m) - b) > OPENER_TW_MMS_MS:
        raise SystemExit(f"⛔ م3 {surah}:{ayah}: MMS {m} يبعد عن نهاية السكتة {b} أكثر من {OPENER_TW_MMS_MS}م.ث")
    return b, {"tool": TW_TOOL, "pauseEndMs": b, "qwaMs": int(q), "qwaConf": float(c), "mmsMs": int(m)}


def opener_timing_start1(tw, surah, pin2):
    """م3أ (‏أمر المالك 2026-11-26): بدءُ الآية 1 = نهايةُ أقرب سكتةٍ إلى بدء MMS (‏التي تلي البسملة/الاستعاذة)، أو 0 إن لم توجد سكتةٌ
    وكان بدءُ MMS ≤600م.ث (‏لا بسملة). يشترط أن يقع بدءُ MMS أو أوّلِ كلمةٍ عند QWA في [B1−300، pin2−300] وأن يكون B1 < pin2."""
    rec = ((tw or {}).get("ayahs") or {}).get("1") or {}
    m, qf, p = rec.get("mms"), rec.get("qwaFirst"), rec.get("pauseMms")
    if m is None:
        raise SystemExit(f"⛔ م3أ {surah}:1: لا بدءَ MMS للحروف")
    if p and len(p) == 2:
        b1 = int(p[1])
    elif int(m) <= 600:
        b1 = 0
    else:
        raise SystemExit(f"⛔ م3أ {surah}:1: لا سكتةَ قبل الحروف وبدؤها {m} (>600م.ث)")
    if not b1 < int(pin2):
        raise SystemExit(f"⛔ م3أ {surah}:1: B1={b1} ليس قبل تثبيت الثانية {pin2}")
    if not any(v is not None and b1 - 300 <= int(v) <= int(pin2) - 300 for v in (m, qf)):
        raise SystemExit(f"⛔ م3أ {surah}:1: لا MMS ({m}) ولا QWA ({qf}) يؤكّد مقطعَ الحروف في [{b1 - 300}، {int(pin2) - 300}]")
    return b1, {"pauseEndMs": b1, "mmsMs": int(m), "qwaFirstMs": (None if qf is None else int(qf))}


def opener_letters_start(wits, surah, riwaya, hmap, want_sha, published_start, pin2, ref2=None, timing=None):
    """بدءُ الآية الأولى الجديد ودليلُه، أو SystemExit بالسبب (‏الشروط ١–٤ أعلاه)."""
    if surah not in letters_opener_surahs(riwaya):
        raise SystemExit(f"⛔ س{surah} ليست في قائمة المطالع المقطّعة المشتقّة من نصّ {riwaya} "
                         "(‏آيتُها الأولى ليست حروفاً وحدها، أو الثانيةُ حروفٌ أيضاً)")
    tdet = b1 = None
    if timing is not None:
        b2, tdet = opener_timing_b(timing, riwaya, surah)
        b1, d1 = opener_timing_start1(timing, surah, pin2)
        tdet = {**tdet, "ayah1": d1}
        if abs(int(pin2) - b2) > W_AGREE_MS:
            raise SystemExit(f"⛔ م3 {surah}:2: التثبيت {pin2} يبعد عن نهاية السكتة {b2} أكثر من {W_AGREE_MS}م.ث")
        if published_start is None:
            raise SystemExit("⛔ م3 لا يُقبل بلا خطّ أساسٍ منشور (‏يلزمه شاهدا Whisper)")
    elif len(wits or {}) < OPENER_MIN_WITNESSES:
        raise SystemExit(f"⛔ مطلعُ الحروف يلزمه {OPENER_MIN_WITNESSES} شاهدان من تشغيلتين (‏وجد {len(wits or {})})")
    ref2 = ref2 if ref2 is not None else heard_gate.disputed_ref_words(riwaya, surah, 2)
    head2 = list(ref2[:min(W_K, len(ref2))])
    got = {}
    for run, w in sorted(wits.items()):
        check_witness(w, surah, hmap, want_sha)
        d, why = _opener_witness(w, head2, pin2)
        if d is None:
            raise SystemExit(f"⛔ مطلعُ {surah}:1: الشاهد {run} — {why}")
        got[str(run)] = d
    if published_start is None:
        # ⭐ بلا خطّ أساسٍ منشور (‏سورةٌ غائبةٌ من الحيّ كلِّها · baseline=none): لا سقفَ منشورَ يُقاس به التمديد، فيُعوَّض بدليلٍ
        #    **أشدّ** لا بأخفّ — كلُّ شاهدٍ يسمع كلمةً قبل مطلع الثانية (‏بعد البسملة)، والشاهدان يتّفقان على أبكرها ضمن
        #    W_AGREE_MS، ومدّةُ الأولى بين OPENER_DUR_MIN_MS وOPENER_DUR_MAX_MS. ما لم يتحقّق ذلك رُدّت السورة.
        early = {r: d["earliestMs"] for r, d in got.items()}
        silent = sorted(r for r, v in early.items() if v is None)
        if silent:
            raise SystemExit(f"⛔ مطلعُ {surah}:1 بلا خطّ أساسٍ منشور: الشاهد {silent[0]} لم يسمع كلمةً قبل مطلع الثانية")
        if max(early.values()) - min(early.values()) > W_AGREE_MS:
            raise SystemExit(f"⛔ مطلعُ {surah}:1 بلا خطّ أساسٍ منشور: الشاهدان يختلفان في أبكر كلمةٍ {sorted(early.values())} "
                             f"(>{W_AGREE_MS}م.ث)")
        new = min(early.values())
        if new < 0:
            raise SystemExit(f"⛔ مطلعُ {surah}:1 يُمَدّ إلى {new} قبل بدء الملفّ")
        if not new < int(pin2):
            raise SystemExit(f"⛔ مطلعُ {surah}:1 عند {new} ليس قبل تثبيت الثانية {pin2}")
        dur = int(pin2) - new
        if not heard_gate.OPENER_DUR_MIN_MS <= dur <= heard_gate.OPENER_DUR_MAX_MS:
            raise SystemExit(f"⛔ مطلعُ {surah}:1 بلا خطّ أساسٍ منشور: مدّتُه {dur}م.ث خارج "
                             f"[{heard_gate.OPENER_DUR_MIN_MS}، {heard_gate.OPENER_DUR_MAX_MS}]")
        return new, {"version": OPENER_VERSION, "baseline": "none", "publishedStartMs": None, "startMs": new,
                     "ayah2PinMs": int(pin2), "maxExtendMs": None, "witnesses": got}
    cands = [int(published_start)] + [d["earliestMs"] for d in got.values() if d["earliestMs"] is not None]
    if b1 is not None:
        cands.append(b1)
    new = min(cands)
    if new < 0:
        raise SystemExit(f"⛔ مطلعُ {surah}:1 يُمَدّ إلى {new} قبل بدء الملفّ")
    if int(published_start) - new > OPENER_MAX_EXTEND_MS:
        raise SystemExit(f"⛔ مطلعُ {surah}:1 يُمَدّ {int(published_start) - new}م.ث قبل بدئه المنشور {published_start} "
                         f"(>{OPENER_MAX_EXTEND_MS}م.ث) — تُردّ السورة")
    if not new < int(pin2):
        raise SystemExit(f"⛔ مطلعُ {surah}:1 عند {new} ليس قبل تثبيت الثانية {pin2}")
    return new, {"version": OPENER_VERSION, "publishedStartMs": int(published_start), "startMs": new,
                 "ayah2PinMs": int(pin2), "maxExtendMs": OPENER_MAX_EXTEND_MS, "witnesses": got,
                 **({"ayah2Timing": tdet} if tdet else {})}


def expected_from_peers(own_durs, peer_med, skip=()):
    """المتوقَّعُ لكلّ آيةٍ = وسيطُ مدّتها عند النظراء × وتيرةُ هذا القارئ.

    الوتيرةُ = وسيطُ (مدّتِه ÷ وسيطِ النظراء) على آياتِ السورة التي ليست في `skip` (‏المثبَّتة وما التهمها)،
    فتُغني عن مقارنةِ قارئٍ بطيءٍ بنظيرٍ سريع."""
    ratios = sorted(own_durs[a] / peer_med[a] for a in own_durs
                    if a in peer_med and a not in skip and peer_med[a] > 0 and own_durs[a] > 0)
    if not ratios:
        return {}
    pace = ratios[len(ratios) // 2]
    return {a: m * pace for a, m in peer_med.items()}


def pin(idx, surah, hmap, pins, trims=None, last_end=None, witness=None, ref_words=None,
        expected=None, evidence=None, witness_fuzzy=False, trim_witnesses=None, trim_evidence=None,
        opener_witnesses=None, opener_evidence=None, disputed=None, own_text=None, opener_no_baseline=False,
        trim_ref_words=None, timing=None):
    """يُعيد (فهرساً جديداً، تقريراً) أو يرفع SystemExit بالسبب.

    `disputed` (‏اختياريّ · تصحيحُ توصيلٍ لقاعدة #101 · 2026-11-10): دالّةٌ `(فهرسٌ_مرشّح، صفوف) ⇒ مجموعةُ الآيات` تحكم على
    ادّعاءات `--disputed` بـ`heard_gate.disputed_verdict` بشروطها الستّة كلّها وسقفِ الـ10٪ **على المرشّح بعد التثبيت**، وترفع
    SystemExit بسبب ردّ أيّ ادّعاءٍ لم يثبت. وما أثبتته وحدَه يُستثنى من الفحص المسبق؛ وأيُّ انحرافٍ غير مدّعى يُردّ كما كان.
    وحكمُ `heard_gate` الكاملُ على المرشّح لا يتغيّر. بلا `disputed` السلوكُ القديمُ حرفاً.

    `own_text` (‏اختياريّ · #107 · 2026-11-10): كـ`disputed` لقاعدة «المرساة المزاحة داخل نصّ الآية نفسِها»
    (‏`heard_gate.own_text_verdict`): دالّةٌ `(فهرسٌ_مرشّح، صفوف، عددُ المتنازَع المقبول) ⇒ مجموعةُ الآيات`؛ السقفُ مشتركٌ مع #101،
    وما أثبتته وحدَه يُستثنى، وترفع SystemExit بسبب ردّ أيّ ادّعاءٍ لم يثبت. بلا `own_text` السلوكُ القديمُ حرفاً.

    `last_end`: نهايةٌ مقيسةٌ لآخر آيةٍ في السورة (‏الفخفاخ 33:73 · 2026-10-05: قُصّت عند مدّةٍ قدّرها ffprobe
    من ترويسة VBR بـ1792.6ث والفكُّ الكامل أطول، فسُمع منها 2.6ث). شرطُها: الآيةُ آخرُ السورة ومثبَّتة،
    والقيمةُ نهايةُ **الأداء نفسِه** الذي ثُبّت عليه بدؤها (‏±150م.ث) — والخريطةُ لا تُقيس إلا صوتاً مفكوكاً.

    `witness` (‏اختياريّ · 2026-11-07): شاهدُ Whisper الإضافيّ (‏مخرَجُ whisper_witness)؛ يُجرَّب **بعد** فشل مسار CTC وحدَه.
    `ref_words(surah, ayah)` ⇐ كلماتُ الآية المرجعيّة مطبَّعة؛ `expected` {آية: مدّةٌ متوقَّعةٌ م.ث}؛
    `evidence` قاموسٌ يُملأ بـ{آية: "ctc" | "ctc+whisper"}. بلا `witness` السلوكُ القديمُ حرفاً."""
    trims = trims or {}
    wpinned = {}
    # ⭐ (2026-11-10 · الكردي س55) الأصلُ الذي يحمل إعلانَ إسقاطٍ يُبنى عليه، والإعلانُ يُورَّث حرفاً (‏`inherit_declaration`)؛
    #    وكان الرفضُ هنا لأنّ التحويلَ الجديد كان يمحوه. ويُردّ تثبيتُ سورةٍ معلَنةِ الغياب أو إعلانٌ لا يتّسق.
    declared_absent(idx, surah)
    if not pins:
        raise SystemExit("⛔ لا تثبيت")
    hmap, part_lo = usable_map(hmap)
    if part_lo is not None:
        early = sorted(a for a, ms in (pins or {}).items() if int(ms) < part_lo)
        early += sorted(a for a, ms in (trims or {}).items() if int(ms) < part_lo)
        if early:
            raise SystemExit(f"⛔ خريطةٌ جزئيّة: لا تثبيتَ ولا قصَّ قبل {part_lo}م.ث (‏بدءُ النافذة + {PARTIAL_MARGIN_MS}) — "
                             f"الآيات {early}")
    if int(hmap.get("surah") or 0) != surah:
        raise SystemExit(f"⛔ الخريطةُ لسورة {hmap.get('surah')} لا {surah}")
    ents = list(idx.get("entries") or [])
    mine = {_key(e["ayahId"])[1]: e for e in ents if _key(e["ayahId"])[0] == surah}
    if not mine:
        raise SystemExit(f"⛔ لا مداخل للسورة {surah}")
    refs = {e.get("fileRef") for e in mine.values()}
    if len(refs) != 1 or hmap.get("fileRef") not in refs:
        raise SystemExit(f"⛔ الخريطةُ سُمعت من {hmap.get('fileRef')} والفهرسُ يشير إلى {sorted(refs)[:2]}")
    present = sorted({_key(e["ayahId"])[0] for e in ents})
    # ⛔ كان الفحصُ يُتخطّى صامتاً إن لم يساوِ طولُ القائمة عدد السور الحاضرة (114 موضعاً وسورةٌ محذوفة) أو جاءت نصّاً.
    try:
        want = index_fields.sha_by_surah(idx, present).get(surah)
    except index_fields.IndexFieldError as exc:
        raise SystemExit(f"⛔ audioSha256 في الفهرس لا تُقرأ ({exc}) — لا تثبيتَ بلا بصمةٍ صالحة")
    if want and want != hmap.get("sha256"):
        raise SystemExit(f"⛔ بصمةُ الصوت المسموع {str(hmap.get('sha256'))[:8]} غيرُ بصمة الفهرس {str(want)[:8]}")
    report = []
    for a, ms in sorted(pins.items()):
        if a not in mine:
            raise SystemExit(f"⛔ {surah}:{a} لا مدخلَ لها")
        hit = [m for m in measured_starts(hmap, a) if abs(m[0] - ms) <= SNAP_MS]
        if not hit and witness is not None:
            # مسارُ الشاهد الإضافيّ: لا يُجرَّب إلا بعد أن يفشل مسارُ CTC بعتباته كما هي.
            if ref_words is None:
                raise SystemExit("⛔ مسارُ Whisper يلزمه نصٌّ مرجعيّ")
            check_witness(witness, surah, hmap, want)
            if timing is not None:
                check_timing_witness(timing, surah, hmap, want)
            c, info = whisper_check(witness, hmap, surah, a, ref_words(surah, a), fuzzy=witness_fuzzy, timing=timing)
            if c is None:
                raise SystemExit(f"⛔ {surah}:{a} بدءٌ {ms} لا يقع على أداءٍ مقيس ولم يُثبته شاهدُ Whisper: {info}")
            if abs(c - ms) > SNAP_MS:
                raise SystemExit(f"⛔ {surah}:{a} بدءٌ {ms} بعيدٌ عن البدء المعتمَد بالشاهدين {c} (>{SNAP_MS}م.ث)")
            hit = [(c, c, "")]
            wpinned[a] = info
            report.append(f"{surah}:{a} ⇐ {c} (CTC بلا شرط الجودة + شاهدُ Whisper: {info})")
            if evidence is not None:
                evidence[a] = ("ctc+whisper~" if info.startswith("~") else "ctc+whisper") + (
                    "+timing" if "mms∧qwa" in info else "")
        elif not hit:
            raise SystemExit(f"⛔ {surah}:{a} بدءٌ {ms} لا يقع على أداءٍ مقيس (المقيس: "
                             f"{[(m[0], m[2]) for m in measured_starts(hmap, a)]})")
        else:
            report.append(f"{surah}:{a} ⇐ {hit[0][0]} ({hit[0][2]})")
            if evidence is not None:
                evidence[a] = "ctc"
        pins[a] = hit[0][0]
    new = {a: dict(e) for a, e in mine.items()}
    for a in sorted(pins):
        new[a]["startMs"] = pins[a]
    order = sorted(new)
    if trims and not trim_witnesses:
        # ⛔ (‏قرار القائد 2026-11-10 · #99) كلُّ `--trim` يلزمه شاهدا Whisper بلا استثناء: الحدُّ المقيسُ بـCTC وحده
        #    قُبل في 55:29 مرّتين خطأً (‏183585 يقطع «شأنٍ» · 187988 يُدخل «فبأي»).
        raise SystemExit("⛔ --trim بلا شاهدَي Whisper (‏--trim-witness-runs) مردود — الحدُّ المقيسُ بـCTC وحده لا يكفي")
    for a in trims:
        if a not in new or (a + 1) not in new or ((a + 1) not in pins and a not in pins):
            raise SystemExit(f"⛔ --trim {a}: يُقصّ آخرُ آيةٍ قبل تثبيتٍ أو آيةٌ مثبَّتة وحدهما")
        bounds = measured_bounds(hmap, [a, a + 1])
        hit = [b for b in bounds if abs(trims[a] - b) <= SNAP_MS]
        if trim_witnesses:
            # ⭐ مسارُ شاهدَي Whisper لحدّ القصّ (‏انظر `trim_from_witnesses`) — إلزاميٌّ لكلّ قصٍّ ولو كان حدّاً مقيساً بـCTC.
            if ref_words is None or (a + 1) not in pins:
                raise SystemExit(f"⛔ قصُّ {surah}:{a} بشاهد Whisper يلزمه نصٌّ مرجعيّ وتثبيتٌ لـ{surah}:{a + 1}")
            # مراجع القصّ: `trim_ref_words` إن أُعطيت (‏الإنتاج: disputed_ref_words كي تُطوى الألف الخنجريّة)،
            # وإلا `ref_words` كما كانت الاختبارات.
            tref = trim_ref_words or ref_words
            b, ev = trim_from_witnesses(trim_witnesses, hmap, surah, a, trims[a], tref(surah, a),
                                        tref(surah, a + 1), pins[a + 1], want,
                                        prev_start=int(new[a]["startMs"]))
            if b <= int(new[a]["startMs"]):
                raise SystemExit(f"⛔ قصُّ {surah}:{a} إلى {b} قبل بدئها {new[a]['startMs']}")
            if trim_evidence is not None:
                trim_evidence[a] = ev
            trims[a] = b
            continue
        if not hit:
            raise SystemExit(f"⛔ قصُّ {surah}:{a} إلى {trims[a]} ليس حدّاً مقيساً")
        trims[a] = min(hit, key=lambda b: abs(trims[a] - b))
    for i, a in enumerate(order):
        nxt = order[i + 1] if i + 1 < len(order) else None
        if nxt is None or (a not in pins and nxt not in pins):
            continue
        if a in trims:
            new[a]["endMs"] = trims[a]
            how = "حدُّ شاهدَي Whisper" if trim_evidence and a in trim_evidence else "حدٌّ مقيس"
            report.append(f"{surah}:{a} نهايتُها ⇐ {trims[a]} ({how}؛ ما بعده تكرارٌ بلا مدخل)")
        elif mine[a].get("endMs") is not None and int(mine[a]["endMs"]) == int(mine[nxt]["startMs"]):
            new[a]["endMs"] = new[nxt]["startMs"]            # كان متّصلاً بتاليه فيبقى متّصلاً
        else:
            new[a]["endMs"] = min(int(mine[a]["endMs"] or 0) or new[nxt]["startMs"], new[nxt]["startMs"])
    if last_end is not None:
        last = order[-1]
        if last != heard_gate_n_ayahs(surah) or last not in pins:
            raise SystemExit(f"⛔ --last-end لآخر آيةٍ في السورة مثبَّتةً وحدها (‏آخرُ الحاضر {surah}:{last})")
        perf = [m for m in measured_starts(hmap, last) if m[0] == pins[last]]
        hit = [m[1] for m in perf if abs(m[1] - last_end) <= SNAP_MS]
        if not hit:
            raise SystemExit(f"⛔ --last-end {last_end} ليس نهايةَ الأداء المثبَّت لـ{surah}:{last} "
                             f"(‏{[(m[0], m[1]) for m in perf]})")
        new[last]["endMs"] = hit[0]
        report.append(f"{surah}:{last} نهايتُها ⇐ {hit[0]} (نهايةُ أدائها المقيس)")
    if opener_witnesses is not None:
        # ⭐ مطلعُ الحروف المقطّعة (‏`opener_letters_start`): الثانيةُ مثبَّتةٌ بالمسار المقيس، والأولى تُمَدّ إلى الوراء وحده.
        if 2 not in pins or 1 in pins or 1 not in new or order[0] != 1:
            raise SystemExit(f"⛔ مطلعُ الحروف: يلزمه تثبيتُ {surah}:2 وحدها ومدخلٌ لـ{surah}:1 غيرُ مثبَّت")
        # ⭐ `opener_no_baseline` (‏سورةٌ غائبةٌ من الحيّ كلِّها): بدءُ الأولى في الأصل المرحليّ ليس منشوراً فلا يُقاس به شيء؛ يُمرَّر None
        #    فيُطبَّق شرطُ «بلا خطّ أساس» الأشدّ، ويردّه الحارسُ إن وجد للسورة مدخلاً منشوراً (‏heard_gate.opener_letters_verdict).
        if timing is not None:
            check_timing_witness(timing, surah, hmap, want)
        st1, ev1 = opener_letters_start(opener_witnesses, surah, idx.get("riwaya") or "hafs", hmap, want,
                                        None if opener_no_baseline else int(mine[1]["startMs"]), pins[2],
                                        timing=timing if (timing is not None and not opener_witnesses) else None)
        new[1]["startMs"], new[1]["endMs"] = st1, pins[2]
        report.append(f"{surah}:1 بدؤها ⇐ {st1} (حدٌّ بلا قياسٍ للحروف {OPENER_VERSION}: "
                      f"{'بلا خطّ أساسٍ منشور' if opener_no_baseline else 'المنشور ' + str(mine[1]['startMs'])} · "
                      f"أبكرُ كلمةٍ قبل مطلع الثانية · نهايتُها تثبيتُ الثانية {pins[2]} · شاهدان {sorted(ev1['witnesses'])})")
        if opener_evidence is not None:
            opener_evidence.update(ev1)
    prev_end = -1
    for a in order:
        e = new[a]
        st, en = int(e["startMs"]), int(e["endMs"])
        if not (0 <= st < en) or st < prev_end:
            raise SystemExit(f"⛔ {surah}:{a}: حدودٌ غيرُ صاعدة ({st}→{en}، والسابقة تنتهي {prev_end})")
        prev_end = en
        if a not in pins and int(e["startMs"]) != int(mine[a]["startMs"]) and not (a == 1 and opener_witnesses is not None):
            raise SystemExit(f"⛔ {surah}:{a}: تغيّر بدءُ آيةٍ غيرِ مثبَّتة")
    for a in sorted(wpinned):
        # ⛔ مدّةُ الآية المثبَّتة بالشاهد 0.5–2× المتوقَّع، والجارةُ السابقة لا تنكمش دون 0.5× مدّتها الأصليّة.
        exp = (expected or {}).get(a)
        if not exp or exp <= 0:
            raise SystemExit(f"⛔ {surah}:{a} لا مدّةَ متوقَّعةَ (نظراء) تُقاس بها — لا يُقبل شاهدُ Whisper بلا مقياس")
        dur = int(new[a]["endMs"]) - int(new[a]["startMs"])
        if not (W_DUR_LO * exp <= dur <= W_DUR_HI * exp):
            raise SystemExit(f"⛔ {surah}:{a} مدّتُها المثبَّتة {dur}م.ث خارج {W_DUR_LO}–{W_DUR_HI}× المتوقَّع {int(exp)}")
        p = a - 1
        if p in new and p not in pins:
            was = int(mine[p]["endMs"]) - int(mine[p]["startMs"])
            now = int(new[p]["endMs"]) - int(new[p]["startMs"])
            if was > 0 and now < W_NEIGHBOUR_MIN * was:
                raise SystemExit(f"⛔ الجارةُ {surah}:{p} تنكمش من {was} إلى {now}م.ث (دون {W_NEIGHBOUR_MIN}×) بتثبيت {a}")
    rows = heard_gate.surah_rows({a: new[a]["startMs"] for a in order}, heard_gate.compact_map(hmap))
    out = dict(idx)
    out["entries"] = [new[_key(e["ayahId"])[1]] if _key(e["ayahId"])[0] == surah else e for e in ents]
    n_disp = 0
    if disputed is not None:
        # ⭐ المدّعى المثبَتُ وحدَه يُستثنى؛ والدالّةُ ترفع SystemExit بسبب كلِّ ادّعاءٍ لم يثبت (‏لا استثناءَ بالادّعاء المجرّد).
        accepted = {int(a) for a in (disputed(out, rows) or ())}
        n_disp = len(accepted)
        for r in rows:
            if r["ayah"] in accepted and r["status"] == "dev":
                r["status"] = "disputed"
    if own_text is not None:
        # ⭐ (‏#107) المرساةُ المزاحةُ داخل نصّ الآية نفسِها: المثبَتُ وحدَه يُستثنى بالقاعدة المستقلّة، والسقفُ مشتركٌ مع المتنازَع.
        accepted_o = {int(a) for a in (own_text(out, rows, n_disp) or ())}
        for r in rows:
            if r["ayah"] in accepted_o and r["status"] == "dev":
                r["status"] = "owntext"
    why = heard_gate.surah_verdict(rows)
    if why:
        raise SystemExit(f"⛔ حكمُ السماع على السورة بعد التثبيت: {why}")
    ebs = dict(idx.get("engineBySurah") or {})
    ebs[str(surah)] = ENGINE
    out["engineBySurah"] = ebs
    out["lowCount"] = sum(1 for e in out["entries"] if e.get("confBand") == "LOW")
    changed = [a for a in order if new[a] != mine[a]]
    return out, report, changed


def heard_gate_n_ayahs(surah):
    from drop_surah import SURAH_AYAHS
    return SURAH_AYAHS[surah - 1]


def load_map(run_id, surah):
    def gh(path, raw=False):
        r = subprocess.run(["gh", "api", path], capture_output=True)
        if r.returncode:
            raise SystemExit(f"⛔ gh api {path}: {r.stderr.decode('utf-8', 'replace')[:200]}")
        return r.stdout if raw else json.loads(r.stdout)
    arts = gh(f"repos/{REPO}/actions/runs/{run_id}/artifacts").get("artifacts", [])
    part = re.compile(rf"heardpart_s{surah:03d}_from(\d+)\.json$")
    for art in arts:
        zf = zipfile.ZipFile(io.BytesIO(gh(f"repos/{REPO}/actions/artifacts/{art['id']}/zip", raw=True)))
        for nm in zf.namelist():
            if nm.endswith(f"heard_s{surah:03d}.json"):
                m = json.loads(zf.read(nm))
                if heard_gate.partial_map_error(m):
                    raise SystemExit(f"⛔ {nm} يحمل {heard_gate.PARTIAL_KEY} باسم الخريطة الكاملة — مردود")
                return m
            g = part.search(nm)
            if g:
                m = json.loads(zf.read(nm))
                if int(m.get(heard_gate.PARTIAL_KEY) or 0) != int(g.group(1)):
                    raise SystemExit(f"⛔ {nm}: بدءُ النافذة في الاسم غيرُ {heard_gate.PARTIAL_KEY} في الخريطة")
                return m
    raise SystemExit(f"⛔ لا خريطةَ سماعٍ للسورة {surah} في مخرَج التشغيلة {run_id}")


def map_from_state_report(rep, surah):
    """خريطةُ سماعٍ كاملةُ الصيغة من تقرير `state-heard/` المكتوب في الدلو بسير `heard_pub.yml` (‏2026-12-03 · محرّك heard_engine).

    ‏`heard_gate.compact_map` تحفظ كلَّ ما يقرؤه `pin` (‏المرساةَ وجودتَها والأداءاتِ) فيُعاد بناؤها بلا فقد: المرساةُ
    `[بدء، نهاية]`، والجودة، والأداءاتُ `[بدء، نهاية، تشابه]`. ⛔ لا يُقبل إلا تقريرٌ فيه خريطةٌ للسورة نفسِها بمراسيها،
    وبصمةُ صوتها وبصمةُ الفهرس تُقارَنان بعد ذلك في `pin` كما هي (‏لا تخفيفَ ولا استثناء): الخريطةُ دالّةٌ في الصوت والنصّ
    لا في توقيتات الفهرس، فتبقى صالحةً للحيّ الذي تبدّلت بصمتُه ما دام صوتُ السورة هو هو."""
    if not isinstance(rep, dict) or rep.get("kind") != "heard":
        raise SystemExit("⛔ تقريرُ state-heard غيرُ صالح (‏kind≠heard)")
    m = (rep.get("maps") or {}).get(str(surah))
    if not isinstance(m, dict) or not m.get("anchors") or int(m.get("surah") or 0) != surah:
        raise SystemExit(f"⛔ لا خريطةَ سماعٍ للسورة {surah} في تقرير state-heard")
    if not m.get("sha256") or not m.get("fileRef"):
        raise SystemExit(f"⛔ خريطةُ السورة {surah} بلا بصمةِ صوتٍ أو بلا ملفّ مصدر")
    hm = {}
    for a, v in m["anchors"].items():
        am, q, occ = (list(v) + [None, None, []])[:3] if isinstance(v, list) else (None, None, [])
        hm[str(a)] = {"anchorMs": am, "anchorQuality": q, "occurrences": [list(o) for o in (occ or [])]}
    return {"surah": surah, "sha256": m["sha256"], "fileRef": m["fileRef"], "totalMs": m.get("totalMs"),
            "engine": m.get("engine"), "heardMap": hm}


WITNESS_WORKFLOW = ".github/workflows/whisper_witness.yml"


TIMING_WORKFLOW = ".github/workflows/timing_witness.yml"


def witness_run_error(run_id, run, workflow=WITNESS_WORKFLOW):
    """⛔ (‏قرار القائد 2026-11-10 · #101) الشاهدُ يُقبل من تشغيلةٍ **ناجحةٍ لسير العمل `whisper_witness.yml`** في هذا المستودع
    على `main` بإطلاقٍ يدويّ — لا من أيّ تشغيلةٍ تحمل ملفّاً بالاسم نفسِه. يُرجع سببَ الردّ أو None."""
    if not re.fullmatch(r"\d{6,15}", str(run_id)):
        return f"معرّفُ التشغيلة {run_id!r} ليس رقماً"
    if not isinstance(run, dict) or str(run.get("id")) != str(run_id):
        return f"لا تشغيلةَ {run_id} في {REPO}"
    if run.get("path") != workflow:
        return f"التشغيلة {run_id} من {run.get('path')} لا من {workflow}"
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        return f"التشغيلة {run_id} لم تنجح ({run.get('status')}/{run.get('conclusion')})"
    if (run.get("repository") or {}).get("full_name") != REPO or (run.get("head_repository") or {}).get("full_name") != REPO:
        return f"التشغيلة {run_id} ليست من {REPO} نفسِه"
    if run.get("head_branch") != "main" or run.get("event") != "workflow_dispatch":
        return f"التشغيلة {run_id} على {run.get('head_branch')}/{run.get('event')} لا على main بإطلاقٍ يدويّ"
    return None


def load_timing_witness(run_id, surah):
    """الشاهدُ الزمنيّ (‏م1) من مخرَج تشغيلةٍ ناجحةٍ لـ`timing_witness.yml` على main بإطلاقٍ يدويّ — بالفحوص نفسِها."""
    def gh(path, raw=False):
        r = subprocess.run(["gh", "api", path], capture_output=True)
        if r.returncode:
            raise SystemExit(f"⛔ gh api {path}: {r.stderr.decode('utf-8', 'replace')[:200]}")
        return r.stdout if raw else json.loads(r.stdout)
    why = witness_run_error(run_id, None if not re.fullmatch(r"\d{6,15}", str(run_id))
                            else gh(f"repos/{REPO}/actions/runs/{run_id}"), workflow=TIMING_WORKFLOW)
    if why:
        raise SystemExit(f"⛔ شاهدٌ زمنيٌّ مردود: {why}")
    want = f"timing-witness-s{int(surah)}-{run_id}"
    for art in gh(f"repos/{REPO}/actions/runs/{run_id}/artifacts").get("artifacts", []):
        if art.get("name") != want or art.get("expired"):
            continue
        zf = zipfile.ZipFile(io.BytesIO(gh(f"repos/{REPO}/actions/artifacts/{art['id']}/zip", raw=True)))
        for nm in zf.namelist():
            if nm.endswith(f"timing_s{int(surah):03d}.json"):
                return json.loads(zf.read(nm))
    raise SystemExit(f"⛔ لا شاهدَ زمنيَّ للسورة {surah} في مخرَج التشغيلة {run_id} ({want})")


WITNESS_ARCHIVE = HERE.parent.parent / "ops" / "evidence" / "witness"
_DIGEST_RE = re.compile(r"SHA256 digest of uploaded artifact zip is ([0-9a-f]{64})")


def _gh_api(path, raw=False):
    r = subprocess.run(["gh", "api", path], capture_output=True)
    if r.returncode:
        raise SystemExit(f"⛔ gh api {path}: {r.stderr.decode('utf-8', 'replace')[:200]}")
    return r.stdout if raw else json.loads(r.stdout)


def logged_artifact_digest(log_text, name):
    """بصمةُ zip المخرَج `name` كما طبعها `actions/upload-artifact` في سجلّ التشغيلة نفسِها، أو None.

    ⛔ لا تُقبل إلا بصمةٌ واحدةٌ يليها مباشرةً سطرُ «Artifact <name>.zip successfully finalized» (‏فلا تُنسب
    بصمةُ مخرَجٍ آخرَ في التشغيلة إلى هذا)."""
    lines = (log_text or "").splitlines()
    found = set()
    for i, ln in enumerate(lines):
        m = _DIGEST_RE.search(ln)
        if not m:
            continue
        nxt = next((x for x in lines[i + 1:i + 4] if "successfully finalized" in x), "")
        if f"Artifact {name}.zip successfully finalized" in nxt:
            found.add(m.group(1))
    return found.pop() if len(found) == 1 else None


def _witness_from_zip(blob, surah):
    zf = zipfile.ZipFile(io.BytesIO(blob))
    for nm in zf.namelist():
        if nm.endswith(f"whisper_s{int(surah):03d}.json"):
            return json.loads(zf.read(nm))
    return None


def archived_witness(run_id, surah, run_log, archive_dir=None):
    """⭐ (‏تدقيق 2026-12-01) الشاهدُ من نسخةٍ مودَعةٍ في المستودع حين يُحذف مخرَجُ Actions — **بلا ثقةٍ بالمودِع**:
    تُقبل النسخةُ `ops/evidence/witness/whisper-witness-s<س>-<تشغيلة>.zip` إن طابقت بصمتُها (‏sha256 للـzip بايتاً)
    البصمةَ التي طبعها `upload-artifact` في **سجلّ التشغيلة نفسِها** على GitHub. فما يُقرأ هو بايتاتُ المخرَج الأصليّ،
    والمستودعُ حافظٌ لا مصدر. يُرجع (الشاهد، None) أو (None، سببُ الردّ)."""
    name = f"whisper-witness-s{int(surah)}-{run_id}"
    d = Path(archive_dir) if archive_dir else WITNESS_ARCHIVE
    f = (d / f"{name}.zip") if d else None
    if not f or not f.is_file():
        return None, "لا نسخةَ مودَعة"
    blob = f.read_bytes()
    want = logged_artifact_digest(run_log, name)
    if not want:
        return None, "لا بصمةَ مخرَجٍ واحدةً في سجلّ التشغيلة"
    got = hashlib.sha256(blob).hexdigest()
    if got != want:
        return None, f"بصمةُ النسخة المودَعة {got[:12]} ≠ بصمة السجلّ {want[:12]}"
    try:
        w = _witness_from_zip(blob, surah)
    except (zipfile.BadZipFile, ValueError) as e:
        return None, f"نسخةٌ تالفة: {e}"
    return (w, None) if isinstance(w, dict) else (None, "لا ملفَّ شاهدٍ للسورة في النسخة")


def run_log_text(run_id, gh=None):
    """نصُّ سجلّات التشغيلة كلّها (‏zip من GitHub)."""
    gh = gh or _gh_api
    blob = gh(f"repos/{REPO}/actions/runs/{run_id}/logs", raw=True)
    zf = zipfile.ZipFile(io.BytesIO(blob))
    return "\n".join(zf.read(n).decode("utf-8", "replace") for n in zf.namelist())


def load_witness(run_id, surah, gh=None, archive_dir=None):
    """شاهدُ Whisper من مخرَج تشغيلة `whisper_witness.yml` على GitHub (‏كما تُقرأ خريطةُ السماع) لا من ملفٍّ يكتبه المُطلِق.
    ⛔ وتُفحص التشغيلةُ نفسُها أوّلاً (‏`witness_run_error`) ثمّ يُقرأ مخرَجُها المسمّى باسمها وحده.
    ⭐ فإن حُذف المخرَج: النسخةُ المودَعة بشرط مطابقة بصمتها لسجلّ التشغيلة (‏`archived_witness`)."""
    gh = gh or _gh_api
    why = witness_run_error(run_id, None if not re.fullmatch(r"\d{6,15}", str(run_id))
                            else gh(f"repos/{REPO}/actions/runs/{run_id}"))
    if why:
        raise SystemExit(f"⛔ شاهدٌ مردود: {why}")
    want = f"whisper-witness-s{int(surah)}-{run_id}"
    for art in gh(f"repos/{REPO}/actions/runs/{run_id}/artifacts").get("artifacts", []):
        if art.get("name") != want or art.get("expired"):
            continue
        w = _witness_from_zip(gh(f"repos/{REPO}/actions/artifacts/{art['id']}/zip", raw=True), surah)
        if w is not None:
            return w
    try:
        log = run_log_text(run_id, gh)
    except (SystemExit, zipfile.BadZipFile) as e:
        log = ""                                                          # noqa: F841 — بلا سجلٍّ لا تُقبل نسخة
        _ = e
    w, why = archived_witness(run_id, surah, log, archive_dir)
    if w is not None:
        return w
    raise SystemExit(f"⛔ لا شاهدَ Whisper للسورة {surah} في مخرَج التشغيلة {run_id} ({want}) — والنسخة المودَعة: {why}")


def peer_medians(cl, bucket, riwaya, surah, own_key, cap=40):
    """وسيطُ مدّة كلّ آيةٍ من السورة عند النظراء المنشورين في الرواية (‏حتى `cap` فهرساً بترتيبٍ ثابت)."""
    keys, tok = [], None
    while True:
        kw = {"Bucket": bucket, "Prefix": f"timings/{riwaya}/"}
        if tok:
            kw["ContinuationToken"] = tok
        r = cl.list_objects_v2(**kw)
        keys += [o["Key"] for o in r.get("Contents", []) if o["Key"].endswith(".jz") and o["Key"] != own_key]
        tok = r.get("NextContinuationToken")
        if not tok:
            break
    durs = {}
    for k in sorted(keys)[:cap]:
        try:
            ix = json.loads(gzip.decompress(cl.get_object(Bucket=bucket, Key=k)["Body"].read()).decode("utf-8"))
        except Exception:                                                # noqa: BLE001
            continue
        for e in ix.get("entries") or []:
            sa, a = _key(e["ayahId"])
            if sa == surah and e.get("endMs") is not None and int(e["endMs"]) > int(e["startMs"]):
                durs.setdefault(a, []).append(int(e["endMs"]) - int(e["startMs"]))
    return {a: sorted(v)[len(v) // 2] for a, v in durs.items() if len(v) >= 3}


def disputed_claims(out, surah, hmap, claims, runs_txt, wits=None):
    """{سورة: {آية: {otherAyah, witnesses}}} لـ`transform.disputedAnchors` — يُحكم عليها هنا بـ`heard_gate.disputed_verdict`
    نفسِها قبل الرفع فلا يُرفع ادّعاءٌ تردّه البوّابة. `wits` {تشغيلة: شاهد} للاختبار، وإلا تُقرأ من مخرَج التشغيلات."""
    import heard_gate as HG                                              # noqa: PLC0415
    if HG.partial_map_error(hmap):
        raise SystemExit(f"⛔ --disputed: {HG.partial_map_error(hmap)}")
    runs = [r.strip() for r in str(runs_txt or "").split(",") if r.strip()]
    if wits is None:
        if len(set(runs)) != len(runs) or len(runs) < HG.DISPUTED_MIN_WITNESSES:
            raise SystemExit(f"⛔ --disputed يلزمه {HG.DISPUTED_MIN_WITNESSES} تشغيلتان متمايزتان في --disputed-runs")
        wits = {r: load_witness(r, surah) for r in runs}
    keep = ("surah", "riwaya", "fileRef", "sha256", "model", "computeType", "ayahs")
    rec = {str(a): {"otherAyah": int(o), "witnesses": {str(r): {k: w.get(k) for k in keep} for r, w in wits.items()}}
           for a, o in sorted(claims.items())}
    present = sorted({_key(e["ayahId"])[0] for e in out["entries"]})
    want = index_fields.sha_by_surah(out, present).get(surah)
    starts = {_key(e["ayahId"])[1]: int(e["startMs"]) for e in out["entries"] if _key(e["ayahId"])[0] == surah}
    cmap = HG.compact_map(hmap)
    rows = HG.surah_rows(starts, cmap)
    probe = dict(out)
    probe["transform"] = {**(out.get("transform") or {}), "disputedAnchors": {str(surah): rec}}
    why, ev = HG.disputed_verdict(surah, rows, cmap, want, probe,
                                 sources={str(r): HG.disputed_src_rec(w) for r, w in wits.items()})
    if why:
        raise SystemExit(f"⛔ المراسي المتنازَعُ عليها لا تجتاز heard_gate: {why}")
    rest = HG.surah_verdict(rows)
    if rest:
        print(f"  ⚠️ بعد قبول المتنازَع عليه تبقى السورةُ مردودةً عند البوّابة: {rest}")
    return {str(surah): rec}


def own_text_claims(out, surah, hmap, claims, runs_txt, wits=None, already=0):
    """{سورة: {آية: {witnesses}}} لـ`transform.ownTextAnchors` (‏#107) — يُحكم عليها هنا بـ`heard_gate.own_text_verdict` نفسِها
    قبل الرفع فلا يُرفع ادّعاءٌ تردّه البوّابة. `already` عددُ المتنازَع (‏#101) المقبول معها (‏السقفُ مشترك).
    `wits` {تشغيلة: شاهد} للاختبار، وإلا تُقرأ من مخرَج التشغيلات."""
    import heard_gate as HG                                              # noqa: PLC0415
    if HG.partial_map_error(hmap):
        raise SystemExit(f"⛔ --own-text: {HG.partial_map_error(hmap)}")
    runs = [r.strip() for r in str(runs_txt or "").split(",") if r.strip()]
    if wits is None:
        if len(set(runs)) != len(runs) or len(runs) < HG.DISPUTED_MIN_WITNESSES:
            raise SystemExit(f"⛔ --own-text يلزمه {HG.DISPUTED_MIN_WITNESSES} تشغيلتان متمايزتان في --own-text-runs")
        wits = {r: load_witness(r, surah) for r in runs}
    rec = {str(a): {"witnesses": {str(r): HG.disputed_src_rec(w) for r, w in wits.items()}} for a in sorted(claims)}
    present = sorted({_key(e["ayahId"])[0] for e in out["entries"]})
    want = index_fields.sha_by_surah(out, present).get(surah)
    starts = {_key(e["ayahId"])[1]: int(e["startMs"]) for e in out["entries"] if _key(e["ayahId"])[0] == surah}
    cmap = HG.compact_map(hmap)
    rows = HG.surah_rows(starts, cmap)
    probe = dict(out)
    probe["transform"] = {**(out.get("transform") or {}), HG.OWNTEXT_KEY: {str(surah): rec}}
    why, _ev = HG.own_text_verdict(surah, rows, cmap, want, probe,
                                   sources={str(r): HG.disputed_src_rec(w) for r, w in wits.items()}, already=already)
    if why:
        raise SystemExit(f"⛔ المراسي المزاحةُ داخل نصّ الآية لا تجتاز heard_gate: {why}")
    return {str(surah): rec}


def parse_ayahs(txt):
    return sorted({int(x) for x in re.split(r"[,،]", txt or "") if x.strip()})


def opener_qalun_claim(out, idx, surah, hmap, tw):
    """دليلُ مطلع الحروف لقالون بالشاهد الزمنيّ (‏`heard_gate.opener_qalun_evidence`) على المرشّح الناتج — أو SystemExit بالسبب.
    الدالّةُ نفسُها التي يحكم بها الحارس، فيتّسق الباني والحارس حرفاً."""
    riw = out.get("riwaya") or "hafs"
    present = sorted({_key(e["ayahId"])[0] for e in out["entries"]})
    want = index_fields.sha_by_surah(out, present).get(surah)
    check_timing_witness(tw, surah, hmap, want)
    cs = heard_gate.by_surah(out["entries"])[surah]
    ps = heard_gate.by_surah(idx["entries"]).get(surah) or {}
    c1, c2 = cs.get(1), cs.get(2)
    if not c1 or not c2 or c1[1] is None or int(c1[1]) != int(c2[0]) or c1[2] != c2[2]:
        raise SystemExit(f"⛔ مطلعُ قالون {surah}:1: نهايةُ الأولى ليست بدءَ الثانية في الملفّ نفسِه")
    peers = heard_gate.opener_qalun_peer_durations(out["entries"], riw, surah)
    ok, ev = heard_gate.opener_qalun_evidence(surah, riw, int(c1[0]), int(c2[0]),
                                              int(ps[1][0]) if ps.get(1) else None, tw, hmap, want, peers)
    if not ok:
        raise SystemExit(f"⛔ مطلعُ قالون {surah}:1: {ev}")
    return ev


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--surah", type=int, required=True)
    ap.add_argument("--run", default="", help="تشغيلةُ ctc_heard_probe (‏build=false) على صوت السورة نفسِه")
    ap.add_argument("--map-state", default="",
                    help="بدلَ --run: مفتاحُ الفهرس المنشور الذي يحمل تقريرُ state-heard له خريطةَ السورة (‏heard_pub؛ "
                         "تبقى مقارنةُ بصمة الصوت والملفّ كما هي) — لتراكب تثبيتاتٍ على مرشّحٍ مسرحيّ مع خرائط الحيّ")
    ap.add_argument("--pin", required=True, help="آية:بدءٌ بالم.ث، مفصولةً بفواصل")
    ap.add_argument("--trim", default="", help="آية:نهايةٌ لما قبل أوّل تثبيت — ⛔ يلزمه --trim-witness-runs (‏#99)")
    ap.add_argument("--last-end", type=int, default=None,
                    help="نهايةٌ مقيسةٌ لآخر آيةٍ في السورة (‏نهايةُ أدائها المثبَّت)")
    ap.add_argument("--witness-run", default="",
                    help="تشغيلةُ whisper_witness: شاهدٌ إضافيٌّ لآياتٍ مرساتُها دون شرط الجودة (‏بلا شرطٍ يُرخى)")
    ap.add_argument("--witness-fuzzy", action="store_true",
                    help="المسارُ المشابه (‏قرار خيط 2.0 2026-11-07 لدورة saad): تشابهُ الكلمات الطرفيّة ≥0.8 بقيد ±20٪")
    ap.add_argument("--timing-witness-run", default="",
                    help="تشغيلةُ timing_witness (‏م1): بدءٌ زمنيٌّ يتّفق عليه MMS∧QWA ≤150م.ث بدلَ طابع Whisper — مع --witness-run وحدها")
    ap.add_argument("--trim-witness-runs", default="",
                    help="تشغيلتا whisper_witness (‏أو أكثر) مفصولتين بفواصل: حدُّ --trim من بدء أوّل كلمةٍ للتالية")
    ap.add_argument("--disputed", default="",
                    help="آية:الآيةُ الأخرى المسموعةُ عند مرساتها، بفواصل (‏heard_gate.disputed_verdict) — مثل 82:81,93:92")
    ap.add_argument("--disputed-runs", default="", help="تشغيلتا whisper_witness (‏أو أكثر) تُضمَّنان دليلاً لكلّ متنازَع")
    ap.add_argument("--own-text", default="",
                    help="آياتٌ مرساتُها مزاحةٌ داخل نصّها نفسِه (‏heard_gate.own_text_verdict · #107)، بفواصل — مثل 51,62")
    ap.add_argument("--own-text-runs", default="", help="تشغيلتا whisper_witness (‏أو أكثر) تُضمَّنان دليلاً لكلّ آيةٍ في --own-text")
    ap.add_argument("--opener-runs", default="",
                    help="تشغيلتا whisper_witness (‏أو أكثر): مطلعُ الحروف المقطّعة — يُثبَّت 2 بـ--pin وتُمَدّ 1 إلى الوراء "
                         f"({OPENER_VERSION})")
    ap.add_argument("--opener-timing", action="store_true",
                    help="م3: مطلعُ الحروف بالشاهد الزمنيّ (‏--timing-witness-run) بدل شاهدَي Whisper — حفص وحده")
    ap.add_argument("--opener-qalun-timing", action="store_true",
                    help="مطلعُ الحروف لقالون بالشاهد الزمنيّ (‏heard_gate.OPENER_QALUN_VERSION): الأولى لا يتحرّك بدؤها، "
                         "ونهايتُها تثبيتُ الثانية المقيس، ويُكتب الدليلُ المحسوب — مع --timing-witness-run وحده")
    ap.add_argument("--opener-no-baseline", action="store_true",
                    help="مع --opener-runs وحدها: سورةٌ غائبةٌ من الحيّ كلِّها فلا بدءَ منشورَ للأولى — يُطبَّق شرطٌ أشدّ "
                         "(‏كلُّ شاهدٍ يسمع كلمةً قبل مطلع الثانية · اتّفاقٌ ≤300م.ث · مدّةٌ 1–8ث) ويردّه الحارسُ إن كانت السورةُ منشورة")
    ap.add_argument("--reason", required=True)
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    if bool(a.run) == bool(a.map_state):
        raise SystemExit("⛔ يلزم واحدٌ من --run أو --map-state (‏لا كلاهما ولا لا شيء)")
    if a.opener_no_baseline and not a.opener_runs:
        raise SystemExit("⛔ --opener-no-baseline لا يعمل إلا مع --opener-runs")
    if a.witness_fuzzy and not a.witness_run:
        raise SystemExit("⛔ --witness-fuzzy لا يعمل إلا مع --witness-run")
    if a.opener_timing and (not a.timing_witness_run or a.opener_runs or a.witness_run):
        raise SystemExit("⛔ --opener-timing يلزمه --timing-witness-run وحده (‏بلا --opener-runs ولا --witness-run)")
    if a.opener_qalun_timing and (not a.timing_witness_run or a.opener_runs or a.witness_run or a.opener_timing):
        raise SystemExit("⛔ --opener-qalun-timing يلزمه --timing-witness-run وحده (‏بلا --opener-runs ولا --witness-run ولا --opener-timing)")
    if a.timing_witness_run and not a.witness_run and not a.opener_timing and not a.opener_qalun_timing:
        raise SystemExit("⛔ --timing-witness-run لا يعمل إلا مع --witness-run (‏السماعُ لـWhisper وحده) أو --opener-timing")
    import promote
    cl, bucket = promote.s3()
    body = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
    live = hashlib.sha256(body).hexdigest()
    if not live.startswith(a.sha):
        raise SystemExit(f"⛔ البصمة لا تطابق: الحيّة {live[:16]} والمطلوبة {a.sha}")
    idx = json.loads(gzip.decompress(body).decode("utf-8"))
    if a.map_state:
        if not re.fullmatch(r"timings/[a-z]+/[A-Za-z0-9_]+\.jz", a.map_state):
            raise SystemExit(f"⛔ --map-state مفتاحُ فهرسٍ منشورٍ وحده: {a.map_state}")
        rep_state = json.loads(cl.get_object(Bucket=bucket, Key=heard_gate.state_key(a.map_state))["Body"].read())
        hmap = map_from_state_report(rep_state, a.surah)
        a.run = f"state-heard:{rep_state.get('run')}"
    else:
        hmap = load_map(a.run, a.surah)
    wit = ref = expected = None
    evidence = {}
    if a.witness_run:
        wit = load_witness(a.witness_run, a.surah)
        riw = idx.get("riwaya") or "hafs"
        ref = lambda s, ay: ref_words_for(riw, s, ay)                    # noqa: E731
        med = peer_medians(cl, bucket, riw, a.surah, a.key)
        own = {_key(e["ayahId"])[1]: int(e["endMs"]) - int(e["startMs"]) for e in idx["entries"]
               if _key(e["ayahId"])[0] == a.surah and e.get("endMs") is not None}
        pins0 = parse_pairs(a.pin)
        expected = expected_from_peers(own, med, skip=set(pins0) | {x - 1 for x in pins0})
    twits, tev = None, {}
    if a.trim_witness_runs:
        runs = [r.strip() for r in a.trim_witness_runs.split(",") if r.strip()]
        if len(set(runs)) != len(runs):
            raise SystemExit("⛔ --trim-witness-runs: تشغيلةٌ مكرّرة")
        twits = {r: load_witness(r, a.surah) for r in runs}
        if ref is None:
            riw = idx.get("riwaya") or "hafs"
            ref = lambda s, ay: ref_words_for(riw, s, ay)                # noqa: E731
    owits, oev = None, {}
    if a.opener_runs:
        runs = [r.strip() for r in a.opener_runs.split(",") if r.strip()]
        if len(set(runs)) != len(runs):
            raise SystemExit("⛔ --opener-runs: تشغيلةٌ مكرّرة")
        owits = {r: load_witness(r, a.surah) for r in runs}
        if ref is None:
            riw = idx.get("riwaya") or "hafs"
            ref = lambda s, ay: ref_words_for(riw, s, ay)                # noqa: E731
    if a.opener_timing:
        owits = {}
        if ref is None:
            riw = idx.get("riwaya") or "hafs"
            ref = lambda s, ay: ref_words_for(riw, s, ay)                # noqa: E731
    dwits = dcheck = None
    if a.disputed:
        druns = [r.strip() for r in str(a.disputed_runs or "").split(",") if r.strip()]
        if len(set(druns)) != len(druns) or len(druns) < heard_gate.DISPUTED_MIN_WITNESSES:
            raise SystemExit(f"⛔ --disputed يلزمه {heard_gate.DISPUTED_MIN_WITNESSES} تشغيلتان متمايزتان في --disputed-runs")
        dwits = {r: load_witness(r, a.surah) for r in druns}
        dclaims = parse_pairs(a.disputed)

        def dcheck(probe, _rows):                                       # noqa: E306
            rec = disputed_claims(probe, a.surah, hmap, dclaims, a.disputed_runs, wits=dwits)
            return {int(k) for k in rec[str(a.surah)]}
    xcheck = None
    if a.own_text:
        xruns = [r.strip() for r in str(a.own_text_runs or "").split(",") if r.strip()]
        if len(set(xruns)) != len(xruns) or len(xruns) < heard_gate.DISPUTED_MIN_WITNESSES:
            raise SystemExit(f"⛔ --own-text يلزمه {heard_gate.DISPUTED_MIN_WITNESSES} تشغيلتان متمايزتان في --own-text-runs")
        xwits = {r: load_witness(r, a.surah) for r in xruns}
        xclaims = parse_ayahs(a.own_text)
        n_dclaims = len(parse_pairs(a.disputed)) if a.disputed else 0

        def xcheck(probe, _rows, already=0):                            # noqa: E306
            rec = own_text_claims(probe, a.surah, hmap, xclaims, a.own_text_runs, wits=xwits, already=already)
            return {int(k) for k in rec[str(a.surah)]}
    tref = None
    if twits is not None:
        _riw = (idx.get("riwaya") or "hafs")
        tref = (lambda s, ay, _r=_riw: heard_gate.disputed_ref_words(_r, s, ay))
    tw_loaded = load_timing_witness(a.timing_witness_run, a.surah) if a.timing_witness_run else None
    out, report, changed = pin(idx, a.surah, hmap, parse_pairs(a.pin), parse_pairs(a.trim),
                               a.last_end, witness=wit, ref_words=ref, expected=expected,
                               evidence=evidence, witness_fuzzy=a.witness_fuzzy,
                               trim_witnesses=twits, trim_evidence=tev,
                               opener_witnesses=owits, opener_evidence=oev, disputed=dcheck, own_text=xcheck,
                               opener_no_baseline=a.opener_no_baseline, trim_ref_words=tref,
                               timing=tw_loaded if not a.opener_qalun_timing else None)
    out["transform"] = {
        **({"truncatedTail": idx["transform"]["truncatedTail"]}
           if isinstance(idx.get("transform"), dict) and idx["transform"].get("truncatedTail") else {}),
        "op": f"heard_pin:{a.surah}", **inherit_declaration(idx, a.key, live),
        "evidenceRun": str(a.run), "evidenceAudioSha256": hmap.get("sha256"),
        **({"evidenceWindowStartMs": int(hmap[heard_gate.PARTIAL_KEY])} if hmap.get(heard_gate.PARTIAL_KEY) else {}),
        "pins": report, "changedAyahs": changed, "reason": a.reason,
        **({"timingWitnessRun": str(a.timing_witness_run)} if a.timing_witness_run else {}),
        "at": int(time.time() * 1000), "by": "pin_heard",
        "note": "بدءُ كلّ آيةٍ مثبَّتةٍ أداءٌ مسموعٌ مقيس؛ ما تكرّر قبله بلا مدخل؛ يلزمه الإحصاءُ الشامل.",
    }
    if a.opener_qalun_timing:
        oev = opener_qalun_claim(out, idx, a.surah, hmap, tw_loaded)
        report.append(f"{a.surah}:1 ⇐ بدؤها المنشور {oev['startMs']} ونهايتُها {oev['ayah2PinMs']} "
                      f"(‏{oev['version']}: MMS∧QWA∧CTC · مدّةُ «{oev['group']}» {oev['durationMs']}م.ث)")
    if oev:
        out["transform"]["openerLetters"] = {str(a.surah): oev}
    if tev:
        out["transform"]["trimWitness"] = {str(k): v for k, v in sorted(tev.items())}
    if a.witness_run:
        out["transform"]["witnessRun"] = str(a.witness_run)
        out["transform"]["pinEvidence"] = {str(k): v for k, v in sorted(evidence.items())}
        if a.witness_fuzzy:
            out["transform"]["witnessFuzzy"] = {"sim": W_FUZZ_SIM, "lenBand": [W_FUZZ_LEN_LO, W_FUZZ_LEN_HI],
                                                "decision": "خيط 2.0 · 2026-11-07 · دورة saad"}
    if a.disputed:
        out["transform"]["disputedAnchors"] = disputed_claims(out, a.surah, hmap, dclaims, a.disputed_runs,
                                                              wits=dwits)
    if a.own_text:
        out["transform"][heard_gate.OWNTEXT_KEY] = own_text_claims(out, a.surah, hmap, xclaims, a.own_text_runs,
                                                                   wits=xwits, already=n_dclaims)
    # ⭐ (تدقيق 2026-11-30) ادّعاءاتُ السماع لسورٍ أخرى لم تُمسّ تُورَّث (‏heard_gate.carry_heard_claims)؛ والحكمُ للبوّابة.
    heard_gate.carry_heard_claims(idx, out, {a.surah})
    preserve_gap_declarations(idx, out)
    preserve_tail_declarations(idx, out)
    blob = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    new_sha = hashlib.sha256(blob).hexdigest()
    target = f"timings-staging/{idx.get('riwaya')}/{idx.get('reciterId')}.{new_sha[:8]}.jz"
    print(f"من {a.key} ({live[:12]}) · س{a.surah} · الخريطة {a.run} ({str(hmap.get('sha256'))[:8]})")
    for r in report:
        print("  📌", r)
    print(f"  آياتٌ تغيّرت حدودُها: {changed}")
    print(f"إلى {target} ({len(blob)} بايت · بصمة {new_sha[:12]})")
    if not a.yes:
        print("(عرضٌ فقط — أضف --yes للرفع)")
        return
    cl.put_object(Bucket=bucket, Key=target, Body=blob, ContentType="application/gzip")
    got = cl.head_object(Bucket=bucket, Key=target)["ContentLength"]
    print(f"↑ رُفع · الدلو {got} · المحلّي {len(blob)} → {'✅' if got == len(blob) else '❌'}")


if __name__ == "__main__":
    main()
