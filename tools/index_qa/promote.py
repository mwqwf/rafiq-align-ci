#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ترقية فهرس توقيتات من الاختبار إلى الإنتاج — بحكمٍ مكتوب لا بقرار لحظة.

    python tools/index_qa/promote.py                 # عرضٌ فقط (الافتراض)
    python tools/index_qa/promote.py --yes           # تنفيذ
    python tools/index_qa/promote.py --only timings/warsh/basit_warsh.jz --yes
    python tools/index_qa/promote.py --prefix tmp/ --self-test --yes   # تجربة

⛔ **ما لا تفعله هذه الأداة أبداً:** لا تحذف كائناً، ولا تُرقّي بلا حكمٍ مكتوب
في `state/`، ولا تكتب فوق مفتاحٍ مجمَّد، ولا «تُصلح» انحرافاً — الانحراف
يُبلَّغ حادثةً لأن الإصلاح يمحو الدليل.

**قائمةٌ بيضاء لا سوداء:** لا يُرقّى إلا ما طابق شروط القبول كلَّها؛ وأيّ حكمٍ
بصيغةٍ غير معروفة **يُرفض** ولا يُجتهد فيه.

**شروط القبول (عقد github-7e صاحب المجلد، 2026-09-02) — وكلٌّ منها من واقعة:**

1. `verdict == "مقبول"` **مطابقةً تامّة** لا بادئة.
2. `fatal == []` — حزامٌ وحمّالة.
3. `sample is not None` — **حكمٌ بلا عيّنة صوتية ليس حكماً**. و«بنيوياً سليم —
   بلا عيّنة صوتية» **لا يُرقّى قطعاً**: البنية لا تشهد للمحتوى (‏`m_sayed_warsh`
   تغطيته 94.7% وبنيته نظيفة وعطبه 10.4%؛ و`huthaify_qalun` أنظف فهرسٍ بنيوياً
   وعطبه 6.2%).
4. `band is None` — عيّنة نطاقٍ واحد (‏`*.band-MED`) معدّلُ عطبها معدّل **تلك
   الشريحة** لا الفهرس، فالترقية بها ترقيةٌ برقمٍ لا يخصّ الملفّ.
5. `sha256` موجودة في الحكم **وتطابق الكائن الحيّ الآن**. ⛔ وهذا أهمّ الشروط:
   **المفتاح لا يعرّف المحتوى** — دُقّق `husary_warsh` لحظة ظهور مفتاحه فكان
   نسخةً ناقصة (110 سور) استُبدلت بعدها بالكاملة، والحكم يُنسب إلى البصمة لا
   إلى الاسم. وحكمٌ بلا بصمة (تقريرٌ قديم) يُرفض ويُعاد تدقيقه.
6. `LastModified` للكائن ليس أحدث من زمن الحكم — بصمةٌ متطابقة مع زمنٍ أحدث
   تعني رفعاً مكرراً: بلاغٌ لا كارثة، والوقوف أسلم.
7. الهدف ليس في `frozen.txt`.
8. **الفهرس نفسه يحمل أثر صقله** (`refineVersion` بقيمة صريحة) — فغيابه يعني
   «لا نعلم أيّ جيلٍ هذا»، ولا يُرقّى مجهولُ الجيل.
9. **ووسمَ اكتماله** (`missing`) بنسبة غيابٍ دون العتبة (‏`GUARD_MAX_MISSING_FRAC`،
   الافتراض 2%) **وبلا انحياز إلى القصر** (`biasedShort`) — فالغياب المنحاز
   بصمةُ ابتلاعٍ في المحاذاة لا صمتٍ عارض. وغيابُ الوسم نفسه رفض: الحقل
   الغائب يُقرأ «لا نعلم»، ولا يُرقّى ما لم يُقَس اكتماله.

**والتجميد أثرٌ مقصود لا جانبيّ (قرار المشرف github-f4، 2026-09-02):** كل فهرس
يُرقّى بحكمٍ **يُضاف إلى `frozen.txt` في العملية نفسها** — إذ لا يجوز أن يكتب
سائقٌ فوق فهرسٍ دُقِّق قبله بلا حكمٍ جديد. ورفعُ التجميد **فعلٌ صريحٌ يملكه الوكيل** (‏D-183): سطرٌ
يُحذف بيد إنسان، وسطرٌ في `PROMOTIONS.md` بسببه.

**والمانيفست يُكتب كتابةً شرطية (‏`If-Match`) لا بقفلٍ محلي:** القفل يحمي من
كاتبين على هذا الجهاز، و`upload_timings.py` يعمل على **خمسة خوادم** لا ترى
قفلنا — فالسباق عبر الشبكة، والقفل يعطي **أماناً ظاهرياً وهو أخطر من انعدامه
لأنه يُسكت القلق** (تشخيص github-7e). فالكتابة هنا: اقرأ ومعك `ETag`، عدّل
صفّك وحده، اكتب بشرط `If-Match`؛ فإن ردّ الخادم 412 فقد سبقك غيرك ⇒ **أعِد
القراءة فترى صفّه** ولا تمحوه. وإن تعذّرت الكتابة الشرطية فلا تُستبدل بقفلٍ
أشدّ: يُبلَّغ ويُوقف، لأن كاتبين بلا شرطٍ ذرّي يتسابقان مهما احتطنا.
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import re
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:                                 # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "work"
CREDS = ROOT / "secure" / "r2_credentials.json"
STATE = HERE / "state"
FROZEN = HERE / "frozen.txt"
LOG = ROOT / "docs" / "qa" / "PROMOTIONS.md"
PUBLIC = os.environ.get(
    "R2_PUBLIC", "https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev")
ACCEPTED = "مقبول"
TAB = chr(9)


_AYAH_COUNTS = [7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43,
                52, 99, 128, 111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88,
                69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59,
                37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
                14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31,
                50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21,
                11, 8, 8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4,
                5, 6]

def _op_mixes_engines(op: str) -> bool:
    """هل يخلط هذا التحويلُ مخرَجَ محرّكين في فهرسٍ واحد؟"""
    return op.startswith(("source_timing_splice", "mixed_engine",
                          "timing_splice"))

CENSUS_PREFIX = "state-census/"

# ⭐ **تحويلاتُ دمجِ سور النقص بمحرّكٍ آخر، ومحرّكُ كلٍّ منها** (‏2026-09-24):
#    ‏`ctc_surah_splice` يدمج سوراً حوذيت بـCTC في فهرسٍ منشورٍ بـWhisper، و
#    ‏`whisper_surah_splice` عكسُه: سوراً حوذيت بـWhisper في فهرسٍ منشورٍ بـCTC
#    (‏المحرّكُ حتميّ، فإعادةُ CTC على نقصه تعيد النقصَ نفسَه).
#    ⛔ مصدرٌ واحدٌ يقرؤه كلُّ حارس (‏`stage_transform` · `census_gate` ·
#    ‏`ci_run --census`) — فلا يُضاف اسمٌ في موضعٍ ويُنسى في جاره فيتسلّل منه
#    دمجٌ بلا إحصاء. والقيمةُ هي المحرّكُ الذي **يجب** أن تُعلَن به كلُّ سورةٍ
#    مأخوذة؛ ومحرّكٌ آخر في الإعلان يُردّ ولا يُصحَّح.
SPLICE_OPS = {"ctc_surah_splice": "ctc-seg-1",
              "whisper_surah_splice": "align-0.2",
              # ⭐ قسمةُ المبتلع بنافذة الجارتين (‏ctc_gapsplit · 2026-09-30): محرّكٌ مستقلٌّ باسمه
              #    فيُعلَن في `engineBySurah` حتى فوق فهرس CTC، ويلزمه الإحصاءُ الشامل كغيره.
              "ctc_gapsplit": "ctc-gapsplit-1",
              # ⭐ خريطةُ السماع ثمّ نوافذُ على مراسٍ مسموعة (‏ctc_heard_map · 2026-10-02): لتسجيلٍ
              #    فيه مادّةٌ زائدةٌ أو تكرار (‏عاصم س38 تراويح 1.58×). محرّكٌ باسمه ويلزمه الإحصاءُ الشامل.
              "ctc_heardmap_splice": "ctc-heardmap-1",
              # ⭐ 2026-10-02: تصحيحُ حدود مرشّح heardmap بما اتّفق عليه النموذجان المثبَّتان (ctc_dualfix).
              "ctc_dualfix_splice": "ctc-dualfix-1",
              "ctc_quran_window": "ctc-quran-window-1",
              "ctc_quran_surah_splice": "ctc-quran-surah-1",
              # توقيت المصدر الرسمي: محرك مستقل، يلزمه إعلان السور والإحصاء الكامل.
              "official_timing_splice": "mp3quran-timing-v1",
              # نطق الحروف مدخل محاذاة مختلف، فلا يرث شهادة CTC المعتادة.
              "ctc_spoken_surah_splice": "ctc-spoken-1",
              "ctc_dual_surah_splice": "ctc-dual-window-1"}


def splice_op_name(op: str) -> str | None:
    """اسمُ تحويل الدمج إن كان `op` منه (‏«الاسم:السور»)، وإلا None."""
    head = str(op or "").strip().split(":", 1)[0]
    return head if head in SPLICE_OPS and ":" in str(op) else None


def census_surahs(idx: dict) -> set[str]:
    """السورُ التي يلزمها إحصاءٌ صوتيٌّ شامل: ما أُعلن بمحرّكٍ غيرِ محرّك الفهرس
    (‏`engineBySurah`) **∪** ما جاء صوتُه من مصدرٍ بديلٍ مسجَّل (‏`sourceBySurah`).

    ⛔ (‏2026-09-28) دمجُ سورةٍ من تسجيلٍ آخر للقارئ في فهرسٍ بالمحرّك نفسِه لا
    يُكتب في `engineBySurah` (‏المحرّكُ لم يتغيّر)، فكان يخرج من الإحصاء وقد تغيّر
    **الصوتُ نفسُه**. فالمصدرُ البديلُ يُحصى كالمحرّك الآخر — يزيد السماعَ ولا
    يُنقصه. ومصدرٌ واحدٌ يقرؤه `census_gate` و`ci_run --census`
    و`splice_census.yml` و`restore_loop.needs_census` فلا يتفرّق الشرط."""
    out = {str(k) for k, v in (idx.get("engineBySurah") or {}).items()
           if v and v != idx.get("engineVersion")}
    out |= {str(k) for k, v in (idx.get("sourceBySurah") or {}).items() if v}
    # Official timing replacements need a full census even on the same timing engine.
    out |= {str(k) for k, v in (idx.get("sourceTimingBySurah") or {}).items() if v}
    return out


def census_gate(cl, bucket, src, live_sha, idx):
    """سببُ ردِّ فهرسٍ مدموجِ المحرّكين، أو None. **الغيابُ ردٌّ لا تساهل.**

    ⭐ إذنُ المالك 2026-09-24 («نفّذ التسريع … المهمُّ ألّا يمسّ القرآنَ بشيء»):
    تُحاذى سورُ النقص وحدها بـCTC وتُدمج في فهرس Whisper المنشور بدل إعادة
    القارئ كاملاً. وحارسُ «فهرسٌ واحد = محرّكٌ واحد» وُضع لأنّ **حكمَ العيّنة
    لا يُعرف على أيّ محرّكٍ وقع**. فالدمجُ لا يمرّ إلا بما يرفع ذلك الجهل:
    **كلُّ آيةٍ** في كلّ سورةٍ أُخذت من المحرّك الآخر مسموعةٌ ومحكومة (‏إحصاءٌ
    لا عيّنة) على **بصمة هذا الفهرس بعينها**، ثمّ حكمُ الملوح الأربعة للفهرس
    كلِّه كما هو. فهو حارسٌ **زائد** على ما قبله لا بديلٌ عنه.
    والعكسُ (‏`whisper_surah_splice`: سورُ Whisper في فهرس CTC) يمرّ بالشرط
    نفسِه حرفاً، لأنّ السجلَّ يُقرأ بما خالف `engineVersion` أيّاً كان.
    """
    tr = idx.get("transform")
    sys.path.insert(0, str(ROOT / 'tools' / 'alignment_v3'))
    from quran_ctc_model import records_error
    model_error = records_error(idx)
    if model_error:
        return model_error
    op = str((tr or {}).get("op") or "") if isinstance(tr, dict) else str(tr or "")
    # ‏السورُ المطلوبُ إحصاؤها: محرّكٌ آخر ∪ مصدرٌ بديل (‏`census_surahs`).
    ebs = census_surahs(idx)
    if not ebs:
        if splice_op_name(op):
            return "تحويلُ دمجٍ بلا سجلّ محرّكاتٍ في الترويسة — إعلانٌ ناقص"
        return None
    key = CENSUS_PREFIX + src.replace("/", "_") + ".json"
    try:
        rep = json.loads(cl.get_object(Bucket=bucket, Key=key)["Body"].read())
    except Exception:                                  # noqa: BLE001
        return (f"سورٌ بمحرّكٍ آخر أو مصدرٍ بديل ({','.join(sorted(ebs, key=int))})"
                f" بلا إحصاءٍ شامل في {key}")
    if rep.get("sha256") != live_sha:
        return "الإحصاءُ الشامل على بصمةٍ أخرى — يُعاد على هذه"
    from spoken_census_witness import report_error as spoken_report_error
    spoken_error = spoken_report_error(rep, idx)
    if spoken_error:
        return spoken_error
    from tail_census_witness import report_error as tail_report_error
    tail_error = tail_report_error(rep, idx)
    if tail_error:
        return tail_error
    # ⭐ 2026-10-02 (‏عاصم س38 · asim.48b0baaa): شاهدُ النوافذ غير الحاسمة — صفٌّ يحمله
    #    يجب أن يكون أصلُه «غير حاسم» وشاهدُه صحيحاً بنسب CI، وإلا رُدّ الإحصاءُ كلُّه.
    #    لا يمسّ حارسَ «>50% غير حاسم» أدناه ولا عتبةَ 5%.
    from window_census_witness import report_error as window_report_error
    window_error = window_report_error(rep, idx)
    if window_error:
        return window_error
    # ⭐ 2026-12-13: شاهدُ Whisper medium للنوافذ الفارغة — يُسقط عدَّ «تعذّر تفريغها» لصفٍّ حملَه صحيحاً
    #    فقط (‏نصُّ الآية بمطابقةٍ صارمة ولا يشبه غيرَها)؛ لا يغيّر حكمَ صفٍّ ولا عتبةً.
    from empty_window_witness import report_error as empty_report_error, residual_errors
    empty_error = empty_report_error(rep, idx)
    if empty_error:
        return empty_error
    got = {str(s) for s in (rep.get("census") or {}).get("surahs") or []}
    if got != ebs:
        return f"الإحصاءُ غطّى {sorted(got, key=int)} والمدموجُ {sorted(ebs, key=int)}"
    # ⛔ **المطلوبُ سماعُه = كلُّ مدخلٍ حاضرٍ في السور المدموجة، آيةً آية** (‏2026-09-30):
    #    كان العدُّ بعدد الرواية، فمرشّحُ قسمة المبتلع (‏ctc_gapsplit) الذي أبقى غياباً موروثاً
    #    من الأب يُردّ لأنّ الغائبَ لا مدخلَ له يُسمع. والشرطُ الصحيح أن **يُسمع كلُّ حاضر** —
    #    ويُقارَن بمجموعة المعرّفات لا بالعدد وحده، فلا يسدّ مسموعٌ مكرّرٌ مكانَ غائب.
    rows = (rep.get("sample") or {}).get("rows") or []
    present = {e["ayahId"] for e in (idx.get("entries") or [])
               if e["ayahId"].split(":")[0] in ebs and e.get("startMs") is not None}
    want = len(present) if present else sum(_AYAH_COUNTS[int(s) - 1] for s in ebs)
    heard = {r.get("aid") for r in rows}
    if len(rows) != want or len(heard) != want or (present and heard != present):
        return f"الإحصاءُ سمع {len(rows)} آيةً والمدموجُ {want} — لا يُقبل ناقص"
    if rep.get("fatal"):
        return "الإحصاءُ وجد خللاً: " + str(rep["fatal"][0])[:80]
    bad = sum(1 for r in rows if r.get("verdict") == "تعذّر")
    nerr = residual_errors(rep)
    if bad or nerr:
        # ⛔ نافذةٌ واحدةٌ تعذّر تفريغُها تكفي للردّ ولو سُمعت آيتُها من نافذةٍ أخرى —
        #    والعلاجُ إعادةُ الإحصاء (‏splice_census.yml ‎force=true) لا تليينُ الشرط.
        return (f"في الإحصاء {bad} آيةً تعذّر سماعُها و{nerr} نافذةً تعذّر تفريغُها"
                " — لا يُحكم على ما لم يُسمع")
    # ⛔ **ما لم يُحسم لم يُسمع** (‏قِيس 2026-09-28 على `asim.9643cf98` س38):
    #    الإحصاءُ «مقبول» بصفر جسيم، و81/88 نافذةً «غير حاسم» لأنّ التفريغ لا
    #    يطابق الآية ولا سابقتها، وعند المقابلة بالنصّ كانت النوافذ تسمع آياتٍ
    #    قبلها بفارقٍ يكبر حتى عشرين آية. فصفرُ الجسيم هناك غيابُ حكمٍ لا سلامة.
    #    ⇒ إن غلب «غير حاسم» على المسموع فالإحصاءُ لم يحكم، ويُردّ. وهذا تشديدٌ
    #    لا يمسّ عتبة 5% للجسيم.
    inc = sum(1 for r in rows if r.get("kind") == "غير حاسم")
    if inc * 2 > want:               # ثابتٌ لا يُقرأ من البيئة
        return (f"الإحصاءُ لم يحكم: {inc}/{want} نافذةً «غير حاسم» (أكثرُ من النصف)"
                " — التفريغ لا يطابق النصّ، فالمحاذاة أو المصدر موضعُ شكّ")
    sev = sum(1 for r in rows if r.get("kind") == "جسيم")
    # ⛔ العتبةُ 5% نفسُها لا تُمسّ؛ وعلى **المجتمع كلِّه** لا تقديرٍ له، فلا
    #    مجالَ ثقةٍ هنا: ليس في الإحصاء الشامل خطأُ معاينةٍ يُحتاط له.
    if sev / want > 0.05:            # ثابتٌ لا يُقرأ من البيئة
        return f"الإحصاءُ الشامل: عطبٌ جسيم {sev}/{want} ({sev / want:.1%}) > 5%"
    return None


def heard_gate_check(cl, bucket, src, live_sha, idx, published):
    """سببُ ردّ المرشّح ببوّابة السماع أو None (‏`heard_gate.py`). **الغيابُ ردّ** متى خالف
    المرشّحُ المنشورَ في سورةٍ واحدة؛ ومرشّحٌ لا يغيّر توقيتَ سورةٍ (‏إسقاطٌ محض) لا يلزمه."""
    import heard_gate as HG
    try:
        pub = json.loads(gzip.decompress(cl.get_object(Bucket=bucket, Key=published)["Body"].read()))
    except Exception:                                  # noqa: BLE001
        pub = None                                     # قارئٌ جديد ⇒ كلُّ سوره «معدّلة»
    if pub is not None and not HG.modified_surahs(idx.get("entries"), pub.get("entries")):
        return None
    try:
        rep = json.loads(cl.get_object(Bucket=bucket, Key=HG.state_key(src))["Body"].read())
    except Exception:                                  # noqa: BLE001
        rep = None
    return HG.gate_error(idx, pub, live_sha, rep)


def s3():
    import boto3
    from botocore.config import Config
    # ⛔ **صبرٌ يناسب شبكةَ المالك** (‏قِيس 2026-09-09): `certify_catalog` سقط
    #    ثلاثَ مرّاتٍ متتاليةً بـ`ReadTimeout` وهو يسحب أحكامَ الصوت (‏~160ك.ب
    #    للحكم الواحد · مئاتُ الأحكام)، **وضاعت في كلّ مرّةٍ نصفُ ساعةٍ من
    #    السحب المنجَز** — لأنّ مهلةَ القراءة الافتراضية ستّون ثانية، وانقطاعُ
    #    التيّار في أثناء قراءة الجسم **لا تُعيده botocore أصلاً** (‏إعادةُ
    #    المحاولة للطلب لا للتدفّق). فالمهلةُ ثلاثُ دقائقَ والمحاولاتُ عشر.
    #    ⛔ ولا يُغيَّر هذا حكماً ولا عتبة — صبرٌ لا غير.
    c = json.loads(CREDS.read_text(encoding="utf-8"))
    cfg = Config(connect_timeout=30, read_timeout=180,
                 retries={"max_attempts": 10, "mode": "standard"},
                 max_pool_connections=10)
    return boto3.client("s3", endpoint_url=c["endpoint"],
                        aws_access_key_id=c["accessKeyId"],
                        aws_secret_access_key=c["secretAccessKey"],
                        region_name="auto", config=cfg), c["bucket"]


FROZEN_KEY = os.environ.get("R2_FROZEN_KEY", "timings/frozen.txt")
HOLD = HERE / "hold.txt"
WITHDRAWN = HERE / "evidence_withdrawn.txt"
WITHDRAWN_MAP = None    # تُملأ مرّةً عند التشغيل (‏`withdrawn()` عند None)
DIAGNOSIS_KEY = "catalog/diagnosis/{riwaya}/{reciter}.json"
# أحكامُ البتر المصدري في مفردات فارز github-12 — تُقرأ ولا يُجتهد فيها.
# (‏`ALIGNMENT_FAILED` ليست منها: الفهرس يغطّي الملفّ والعلّة في المحاذاة.)
TRUNCATED_VERDICTS = {"AUDIO_SHORT"}
SOURCE_OVERRIDES = ROOT / "tools" / "ci_fleet" / "source_overrides.json"



def withdrawn():
    """القرّاء الذين سقط شاهدُهم: المعرّف ← (لحظةُ السحب ثوانيَ، السبب).

    الملفّ `evidence_withdrawn.txt` يشرح الحادثة كاملة. والمهمّ هنا: الحاجز
    **زمنيّ لا أبديّ** — يقارن زمنَ الحكم بلحظة السحب، فأيّ حكمٍ جديد يمرّ
    بلا لمس الملفّ. (‏وحاجزٌ يحتاج من يرفعه يدوياً يُنسى مرفوعاً أو مسدلاً.)
    """
    out = {}
    if not WITHDRAWN.exists():
        return out
    for raw in WITHDRAWN.read_text(encoding="utf-8").splitlines():
        if raw.startswith("#") or not raw.strip():
            continue
        parts = [x for x in raw.split(TAB)] if TAB in raw else raw.split(None, 2)
        if len(parts) < 2:
            continue
        rid, when = parts[0].strip(), parts[1].strip()
        why = parts[2].strip() if len(parts) > 2 else "شاهدٌ مسحوب"
        try:
            ts = datetime.datetime.strptime(
                when, "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            raise SystemExit(f"⛔ لحظة سحبٍ غير مقروءة في {WITHDRAWN.name}: {when!r}")
        out[rid] = (ts, why)
    return out

def held():
    """المحجوزون: المفتاح ← سببُ حجزه."""
    out = {}
    if not HOLD.exists():
        return out
    for raw in HOLD.read_text(encoding="utf-8").splitlines():
        if raw.startswith("#") or not raw.strip():
            continue
        parts = raw.split(TAB, 1) if TAB in raw else raw.split(None, 1)
        if len(parts) == 2:
            out[parts[0].strip()] = parts[1].strip()
        elif len(parts) == 1:
            out[parts[0].strip()] = "محجوزٌ بلا سببٍ مكتوب"      # لا يسقط حجزٌ لغياب علّته
    # ⛔ **حارسُ شكلِ المفتاح (‏وقعت الحادثة 2026-09-03):** الحجزُ يُطابَق على
    #    **الهدف** `timings/<الرواية>/<المعرّف>.jz` مطابقةً حرفية. فمن كتب مفتاح
    #    **المصدر** (`timings-staging/…`) أو ألحق بصمةً (`…/<id>.<sha>.jz`) كتب
    #    حجزاً **لا يُطابق شيئاً أبداً** — ويبقى ساكتاً: لا خطأ، ولا حماية.
    #    وثمنُه أنّ مَن قرأ الملفّ حسِب الفهرس محجوزاً وهو سائبٌ إلى الإنتاج.
    #    ⇒ يُنبَّه ولا يُحذف: الحذفُ يُخفي ما كُتب، والتنبيهُ يُصلحه صاحبُه.
    #    ⭐ **وصيغةٌ ثانيةٌ مقصودة (2026-09-28):** مفتاحُ المرشّح بعينه
    #    `timings-staging/<الرواية>/<المعرّف>.<بصمة8>.jz` يحجز **تلك البصمة
    #    وحدها** ويترك الهدفَ مفتوحاً لغيرها — لإعادة المنشور إلى نسخةٍ سابقة
    #    مع بقاء المرشّح الأحدث محجوزاً (‏أمر المالك في ناصر المجد). والحجزُ
    #    بهذه الصيغة يزيد ما يُحجب ولا يُنقصه: الهدفُ المحجوز يبقى محجوزاً.
    bad = [k for k in out
           if not (re.fullmatch(r"timings/[^/]+/[^/.]+\.jz", k)
                   or re.fullmatch(r"timings-staging/[^/]+/[^/.]+\.[0-9a-f]{8}\.jz", k))]
    if bad:
        print("⚠️ مفاتيحُ حجزٍ لا تُطابق شكلَ الهدف فلا تحجب شيئاً: "
              + " · ".join(bad), file=sys.stderr)
    return out


def truncation(cl, bucket, riwaya, reciter, index_etag=None):
    """سورٌ موسومةٌ ببترٍ في المصدر — من تشخيص الكتالوج (github-12).

    يُرجع (قائمة السور، هل وُجد التشخيص أصلاً). ⛔ **والبترُ المصدري لا يكشفه
    شيءٌ ممّا نفحصه:** `husary_douri` سورةُ الفرقان فيه مفهرسةٌ **77/77 بلا
    سقوطٍ ولا LOW وببصمة صوتٍ مطابقة**، وملفُّها 62% من طوله — فهو **توقيتٌ
    تامّ الظاهر على صوتٍ غير موجود**. ولا يكشفه إلا قياس المدة.
    """
    key = DIAGNOSIS_KEY.format(riwaya=riwaya, reciter=reciter)
    try:
        data = json.loads(cl.get_object(Bucket=bucket, Key=key)["Body"].read())
    except Exception as ex:  # noqa: BLE001
        code = str(getattr(ex, "response", {}).get("Error", {}).get("Code", ""))
        if code not in ("NoSuchKey", "404") and "NoSuchKey" not in str(ex):
            return [], "stale"   # تعذّرُ القراءة ≠ غيابُ التشخيص: يُحجز ولا يُرقّى
        return [], "missing"
    # **الهوية لا الترتيب الزمني** (‏`schema: 2` من github-12): التشخيص يصف
    # فهرساً بعينه فيحمل بصمته (`indexETag`). والطابع الزمني يقول **متى كُتب**
    # ولا يقول **عمّ كُتب** — فتشخيصٌ أُعيد توليده من فهرسٍ قديم يبدو أحدثَ من
    # الفهرس الجديد، فيُحكم به على ما لا يخصّه. وهي علّة «السجلّ يصف لحظته لا
    # لحظتك» في ثوبٍ رابع.
    tag = data.get("indexETag")
    if index_etag and tag and tag.strip("\"") != index_etag.strip("\""):
        return [], "stale"
    # ⛔ **يُقرأ الحكم ولا تُخترع عتبة.** كانت القاعدة هنا «نسبة المدة < 0.9»
    # فقاستُ على الأربعين فأمسكت **255 سورة** والمبتور فيها **ثلاث**: البقيّة
    # `ALIGNMENT_FAILED` بنسبٍ 0.85–0.89 و`indexSpanShare` ≈ 0.98 — أي أنّ
    # الفهرس يغطّي الملفّ والعلّة في المحاذاة لا في الصوت. فعتبتي كانت تحجب
    # عشرات الفهارس **بالسبب الخطأ**، وصاحبُ الفارز أعلم بمعنى أرقامه.
    bad = [row for row in (data.get("weakSurahs") or [])
           if str(row.get("verdict") or "").upper() in TRUNCATED_VERDICTS
           or "TRUNCAT" in str(row.get("verdict") or "").upper()]
    return bad, "match"


def declared_truncated_tail(idx, surah):
    """هل تُعالج السورةُ الموسومةُ بالبتر بنشرِ **بادئتها المعلَنةِ الذيل** لا بتوقيتٍ تامّ الظاهر؟

    ⭐ أمرُ المالك 2026-10-02: «إن كان البترُ في أوّل السورة أو آخرها فلا بأس يُعلَن ذلك،
    لكن إن كان في الوسط تُلغى السورةُ بأكملها» — ⭐ **ثمّ عُدّلت الوسطيّةُ بأمر 2026-10-31**:
    تُحجب الآياتُ الغائبةُ وحدَها بدليلٍ لكلّ آية (‏`declared_truncated_gaps` أدناه)، والإسقاطُ الكامل
    لما تجاوز ربعَ السورة. وحارسُ البتر وُضع يمنع **توقيتاً تامَّ
    الظاهر على صوتٍ ناقص** (الحافظُ يسمع موضعاً ويقرأ غيره). والبادئةُ 1..N التي يُعلَن
    ذيلُها غائباً ليست ذلك: كلُّ مدخلٍ منشورٍ له صوتُه، وما لا صوتَ له **لا مدخلَ له**
    ويراه المستخدمُ غياباً بسببه. فلا يُعفى إلا بشروطٍ مجتمعة، وإلا بقي حارسُ البتر مغلقاً:
      ① `transform.truncatedTail[س]` يسمّي N (1 ≤ N < عدد الرواية) بسبب `source_truncated`
      ② مداخلُ السورة **هي** 1..N متّصلةً — لا فجوةَ ولا مدخلَ بعد N
      ③ `missing.ids` يعدّ N+1..آخرها كلَّها غائبةً
      ④ `transform.op` يحمل `declare_gap:س` ومعه `reasonCode = SOURCE_TRUNCATED` و`reasonUser`
         — فالتطبيقُ لا يعرض سببَ النقص إلا بهما (`TimingIndexRepository.kt`).
    """
    try:
        surah = int(surah)
    except (TypeError, ValueError):
        return False, "رقم السورة غير صالح"
    if not 1 <= surah <= len(_AYAH_COUNTS):
        return False, "رقم السورة خارج المصحف"
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    rec = ((tr or {}).get("truncatedTail") or {}).get(str(surah))
    count = _AYAH_COUNTS[surah - 1]
    if not isinstance(rec, dict):
        return False, "لا إعلانَ ذيلٍ مبتور في الترويسة"
    n = rec.get("published")
    if (type(n) is not int or not 1 <= n < count or rec.get("reason") != "source_truncated"
            or rec.get("absentFrom") != n + 1 or rec.get("absentTo") != count):
        return False, f"إعلانُ الذيل المبتور غيرُ سويّ: {rec}"
    have = sorted(int(str(e.get("ayahId")).split(":")[1]) for e in (idx.get("entries") or [])
                  if str(e.get("ayahId") or "").split(":", 1)[0] == str(surah))
    if have != list(range(1, n + 1)):
        return False, f"مداخلُ السورة ليست البادئةَ 1..{n} متّصلة ({len(have)} مدخلاً)"
    ids = set((idx.get("missing") or {}).get("ids") or [])
    tail = {f"{surah}:{k}" for k in range(n + 1, count + 1)}
    if not tail <= ids:
        return False, "وسمُ الاكتمال لا يعدّ الذيلَ كلَّه غائباً"
    declared = set()
    for m in re.findall(r"declare_gap:([\d,\s]+)", str(tr.get("op") or "")):
        declared |= {int(x) for x in re.findall(r"\d+", m)}
    code, user = surah_declaration(tr, surah)
    if surah not in declared or code != "SOURCE_TRUNCATED" or not user:
        return False, "النقصُ غيرُ معلَنٍ للمستخدم (declare_gap + SOURCE_TRUNCATED + reasonUser)"
    return True, f"بادئةٌ متّصلة 1..{n} والذيل {n + 1}..{count} معلَنٌ غائباً بسبب source_truncated"


def surah_declaration(tr, surah):
    """(رمزُ السبب، نصُّه للمستخدم) لسورةٍ معلَنة.

    ⭐ (قرار القائد 2026-11-10 · akri_qalun.b99e3573): ترويسةٌ تجمع إعلاناتٍ بأسبابٍ مختلفة تحمل لكلّ سورةٍ
    سجلَّها في `transform.declarations[س]`، فيُقرأ رمزُها منه **وحدَه** — ولا يُقبل الرمزُ الأعلى بديلاً عنه
    حين يوجد الحقل (‏فلا تُعفى سورةٌ برمز سورةٍ أخرى). وبلا الحقل يبقى السلوكُ الأصليّ حرفاً: الرمزُ الأعلى."""
    decls = (tr or {}).get("declarations")
    if isinstance(decls, dict):
        d = decls.get(str(surah))
        if not isinstance(d, dict) or d.get("op") != "declare_gap":
            return None, None
        return d.get("reasonCode"), str(d.get("reasonUser") or "").strip() or None
    return (tr or {}).get("reasonCode"), (tr or {}).get("reasonUser")


# ⭐ **عدّادُ الغياب برمزه** (‏أمر القائد 2026-11-10 · تشديد): رمزُ الإعلان ⇒ مفتاحُه في `missing.byReason`.
#    و`source_truncated` لا يعدّ إلا ما رمزُه SOURCE_TRUNCATED، فهو وحدَه يُعفي من عتبة الغياب ومن MIN_COV.
REASON_KEYS = {"SOURCE_TRUNCATED": "source_truncated", "OTHER": "other", "SOURCE_CORRUPT": "source_corrupt",
               "NO_PUBLISHED_RECORDING": "no_published_recording", "TIMING_UNDER_REPAIR": "timing_under_repair"}


def declared_surah_codes(tr):
    """{س: رمز} لكلّ سورةٍ معلَنةٍ في الترويسة (‏`drop_surah:` · `declare_gap:` · `dropSurah`).

    رمزُ السورة من سجلّها في `declarations` حين يوجد، وإلا فالرمزُ الأعلى (‏`None` بلا رمز)."""
    if not isinstance(tr, dict):
        return {}
    top = tr.get("reasonCode")
    decls = tr.get("declarations") if isinstance(tr.get("declarations"), dict) else {}
    out = {}
    for seg in str(tr.get("op") or "").split("|"):
        name, _, nums = seg.strip().partition(":")
        if name in ("drop_surah", "declare_gap"):
            out.update({int(x): top for x in re.findall(r"\d+", nums)})
    for x in tr.get("dropSurah") or []:
        if type(x) is int:
            out[x] = top
    for k, d in decls.items():
        if str(k).isdigit() and isinstance(d, dict):
            out[int(k)] = d.get("reasonCode")
    return out


def truncation_excused(idx):
    """عددُ الغياب المعفى من العتبة: `byReason.source_truncated` بعد طرح كلِّ غائبٍ من سورةٍ معلَنةٍ برمزٍ غيرِ
    SOURCE_TRUNCATED — فعدّادٌ قديمٌ ضمّ رموزاً أخرى (‏كان `drop_surah` يعدّ كلَّ محذوفٍ فيه) لا يُعفي ما ليس بتراً."""
    miss = idx.get("missing") if isinstance(idx.get("missing"), dict) else {}
    count = int(miss.get("count") or 0)
    st = int((miss.get("byReason") or {}).get("source_truncated", 0) or 0)
    other = {s for s, c in declared_surah_codes(idx.get("transform")).items() if c != "SOURCE_TRUNCATED"}
    not_trunc = sum(1 for i in (miss.get("ids") or []) if str(i).split(":", 1)[0].isdigit()
                    and int(str(i).split(":", 1)[0]) in other)
    return max(0, min(st, count - not_trunc))


INHERITED_DROPS = ROOT / "ops" / "INHERITED_DROP_DECLARATIONS.json"
INHERITED_TITLE = "موروث قبل #103"


def load_inherited_declarations(path=None):
    """صفوفُ «موروث قبل #103» (‏حكم القائد 2026-11-10): `{مفتاحُ المنشور: {"س": رمز}}`.

    كلُّ إسقاطٍ معلَنٍ برمزٍ غيرِ البتر كان منشوراً قبل تشديد العدّاد يُكتب صفّاً مؤرَّخاً: العنوانُ «موروث قبل #103»
    · المفتاحُ `timings/<رواية>/<قارئ>.jz` · `sha8` الحيّ يومَها · السورُ برموزها · والسندُ نصّاً غيرَ فارغ.
    وما نقص حقلاً أو فسد شكلُه يُهمل. والملفُّ المفقود أو التالف يعني `{}` (‏فلا يُعفى شيء)."""
    try:
        rows = json.loads(Path(path or INHERITED_DROPS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or r.get("title") != INHERITED_TITLE:
            continue
        key, sha8, ss, basis = r.get("key"), r.get("sha8"), r.get("surahs"), r.get("basis")
        if not (isinstance(key, str) and re.fullmatch(r"timings/[a-z_]+/[A-Za-z0-9_.-]+\.jz", key)):
            continue
        if not (isinstance(sha8, str) and re.fullmatch(r"[0-9a-f]{8}", sha8)):
            continue
        if not (isinstance(ss, dict) and ss and all(str(k).isdigit() and 1 <= int(k) <= 114
                                                   and (v is None or isinstance(v, str)) for k, v in ss.items())):
            continue
        if not (isinstance(basis, list) and any(isinstance(b, str) and b.strip() for b in basis)):
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("date") or "")):
            continue
        out.setdefault(key, {}).update({str(k): v for k, v in ss.items()})
    return out


def inherited_protected(idx, inherited):
    """سورٌ يحميها صفٌّ موروث: معلَنةٌ في الفهرس برمزٍ غيرِ البتر، **ورمزُها هو المكتوبُ في صفّ قارئها بعينه**.
    سورةٌ أخرى أو رمزٌ آخر لا يحميه الصفّ — يلزمه صفٌّ جديد في OWNER_DROP_APPROVALS.
    ⭐ (حكم القائد 2026-11-10) الربطُ بالمفتاح المنشور والسورة والرمز معاً، و`sha8` سجلٌّ لا شرط — فترقيةٌ ترث
    الإعلانَ نفسَه تبقى محميّة. ⛔ وتسقط الحمايةُ عن سورةٍ عادت مداخلُها كاملةً: الإعلانُ حينئذٍ لا موضعَ له."""
    rows = (inherited or {}).get(f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz") or {}
    have = {}
    for e in idx.get("entries") or []:
        sn = str(e.get("ayahId") or "").split(":", 1)[0]
        if sn.isdigit():
            have[int(sn)] = have.get(int(sn), 0) + 1
    return {s for s, c in declared_surah_codes(idx.get("transform")).items()
            if c != "SOURCE_TRUNCATED" and str(s) in rows and rows[str(s)] == c
            and 1 <= s <= len(_AYAH_COUNTS) and have.get(s, 0) < _AYAH_COUNTS[s - 1]}


def inherited_additions(idx, inherited, coded_approved=frozenset()):
    """سورٌ أو رموزٌ **جديدة** فوق صفٍّ موروثٍ لهذا القارئ بلا صفِّ موافقةٍ جديد — المرشّحُ يُردّ بها.
    (سورةٌ معلَنةٌ برمزٍ غيرِ البتر ليست في الصفّ، أو في الصفّ برمزٍ آخر.)"""
    rows = (inherited or {}).get(f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz")
    if not rows:
        return []
    return sorted(s for s, c in declared_surah_codes(idx.get("transform")).items()
                  if c != "SOURCE_TRUNCATED" and rows.get(str(s), "∅") != c
                  and s not in set(coded_approved or ()))


def _missing_in(idx, surahs):
    miss = idx.get("missing") if isinstance(idx.get("missing"), dict) else {}
    return sum(1 for i in (miss.get("ids") or []) if str(i).split(":", 1)[0].isdigit()
               and int(str(i).split(":", 1)[0]) in surahs)


def gate_excused(idx, coded_approved=frozenset(), inherited=None):
    """الغيابُ المعفى من العتبة: البترُ (‏`truncation_excused`) · وما يحميه صفٌّ موروثٌ **بقدر ما عدّه عدّادُ البتر
    القديم لا أكثر** (‏فلا يُعفى اليومَ ما لم يكن معفى أمس) · وما يسمّيه صفُّ موافقةٍ جديد لهذا المرشّح."""
    if inherited is None:
        inherited = load_inherited_declarations()
    miss = idx.get("missing") if isinstance(idx.get("missing"), dict) else {}
    count = int(miss.get("count") or 0)
    st = int((miss.get("byReason") or {}).get("source_truncated", 0) or 0)
    prot = inherited_protected(idx, inherited)
    appr = {s for s, c in declared_surah_codes(idx.get("transform")).items()
            if c != "SOURCE_TRUNCATED" and s in set(coded_approved or ()) and s not in prot}
    base = min(st, truncation_excused(idx) + _missing_in(idx, prot))
    return min(count, base + _missing_in(idx, appr))


def coded_drop_gate(idx, live, approved):
    """⛔ حجبٌ **جديدٌ** برمزٍ غيرِ SOURCE_TRUNCATED لا يمرّ إلا بباب الإسقاط المعلن: صفٌّ في
    `OWNER_DROP_APPROVALS.json` لمفتاح المرشّح يسمّي سورَه (‏`approved`). والجديدُ ما لم يُعلنه المنشورُ
    (‏`live`) بالرمز نفسِه — فالإعلانُ الموروثُ كما هو لا يُطلب له صفٌّ ثانٍ. يُرجع سببَ الردّ أو None."""
    old = declared_surah_codes((live or {}).get("transform")) if isinstance(live, dict) else {}
    new = sorted(s for s, c in declared_surah_codes(idx.get("transform")).items()
                 if c != "SOURCE_TRUNCATED" and old.get(s, "∅") != c)
    lacking = [s for s in new if s not in set(approved or ())]
    if lacking:
        codes = sorted({str(declared_surah_codes(idx.get("transform")).get(s)) for s in lacking})
        return (f"حجبٌ برمز {'/'.join(codes)} للسور {lacking} بلا صفّ موافقةٍ في OWNER_DROP_APPROVALS "
                f"لهذا المفتاح — الإعفاءُ والحجبُ بغير البتر بابُهما الصفّ")
    return None


# ⭐ قائمةُ أسباب الحجب الوسطيّ **مغلقةٌ على رمزين** (‏أمر القائد): الرمزُ ⇒ مفتاحُ `missing.byReason` ورمزُ `truncatedGaps[س].reason`.
# والثاني «توقيتٌ قيد الإصلاح»: آياتٌ منشورةٌ يُسمع في مدخلها صوتُ آيةٍ أخرى فتُحجب مؤقّتاً إلى أن يُصلح توقيتُها —
# السببُ فيه ليس بتراً في المصدر، ولذا لا يُسمّى بتراً ولا يُعدّ في `byReason.source_truncated` (‏فلا يدخل في إعفاء العتبة).
GAP_REASON_CODES = {"SOURCE_TRUNCATED": "source_truncated", "TIMING_UNDER_REPAIR": "timing_under_repair"}


def heard_evidence_ok(rec):
    """دليلُ سماعٍ لآيةٍ من نوع «صوتُ غيرها»: `rec["heard"] = {witness, runId, text}` كلُّها حاضرة.
    الشاهدُ اسمُه نصّ، ورقمُ التشغيلة عددٌ موجبٌ (‏أو نصٌّ رقميّ)، ونصُّ ما سُمع غيرُ فارغ."""
    h = rec.get("heard") if isinstance(rec, dict) else None
    if not isinstance(h, dict):
        return False
    run = h.get("runId")
    run_ok = (type(run) is int and run > 0) or (isinstance(run, str) and run.isdigit() and int(run) > 0)
    return bool(str(h.get("witness") or "").strip() and run_ok and str(h.get("text") or "").strip())


def gap_declared_present_error(idx):
    """⛔ سببُ رفضٍ إن أعلن المرشّحُ غيابَ آيةٍ لها مدخلٌ فيه، وإلا None.

    `transform.truncatedGaps[س].absent` تعدّ آياتٍ **غائبةً**؛ فإن بقيت فيها آيةٌ استُرجعت (‏صار لها مدخل) كان الإعلانُ
    كاذباً على آيةٍ حاضرة: يُخفيها التطبيقُ أو يُنبئ المستخدمَ بغيابها وهي مسموعة. تشديدٌ لا إرخاء: لا يُرخي حارساً."""
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    gaps = tr.get("truncatedGaps") if isinstance(tr.get("truncatedGaps"), dict) else {}
    have = {str(e.get("ayahId")) for e in (idx.get("entries") or []) if isinstance(e, dict)}
    bad = []
    for k, rec in gaps.items():
        if not isinstance(rec, dict):
            continue
        for a in rec.get("absent") or []:
            if f"{k}:{a}" in have:
                bad.append(f"{k}:{a}")
    if bad:
        return ("⛔ إعلانُ الحجب الوسطيّ يشمل آياتٍ حاضرةً لها مداخل: "
                + "، ".join(sorted(bad, key=lambda x: tuple(int(p) for p in x.split(":") if p.isdigit())))
                + " — يُحذف من الإعلان كلُّ ما استُرجع")
    return None


def gap_reason_count_error(idx):
    """⛔ سببُ رفضٍ إن لم يساوِ `missing.byReason.timing_under_repair` مجموعَ الآيات المعلَنة في
    `transform.truncatedGaps` بسبب timing_under_repair، وإلا None.

    هذا الرمزُ لا يولد إلا من إعلان حجبٍ وسطيّ (‏drop_ayahs)، فكلُّ زيادةٍ فيه غيابٌ بلا إعلانٍ يُلبَس سببَ
    «قيد الإصلاح»، وكلُّ نقصٍ إعلانٌ بلا عدّاد. وقعت (‏noah_warsh 2026-11-20): استرجاعُ 5:20 و5:36 طُرح من
    source_truncated فصار 54:16-17 معدوداً «قيد الإصلاح» بلا إعلان. تشديدٌ لا إرخاء: لا يمسّ source_truncated
    ولا عتبةَ 5٪ ولا شرطاً قائماً (‏الشرط ④ في declared_truncated_gaps يبقى كما هو).
    ⚠️ (2026-11-20) أداةُ تشخيصٍ لا حارسٌ في index_gate: عدّاداتُ فهارسَ حيّةٍ كثيرةٍ تاريخيّةٌ لا تساوي ترويستَها
    (‏harraz 190 مقابل 4 غائبات)، فالحارسُ هو `gap_reason_shift_error` المقارِنُ بالأصل."""
    miss = idx.get("missing") if isinstance(idx.get("missing"), dict) else {}
    have = int((miss.get("byReason") or {}).get("timing_under_repair", 0) or 0)
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    gaps = tr.get("truncatedGaps") if isinstance(tr.get("truncatedGaps"), dict) else {}
    want = sum(len(rec.get("absent") or []) for rec in gaps.values()
               if isinstance(rec, dict) and rec.get("reason") == "timing_under_repair")
    if have != want:
        return (f"⛔ byReason.timing_under_repair = {have} والمعلَنُ بهذا السبب في truncatedGaps = {want}"
                " — عدّادُ «قيد الإصلاح» لا يطابق إعلانَه")
    return None


def gap_reason_shift_error(idx, parent):
    """⛔ سببُ رفضٍ إن لم ينقص `byReason.timing_under_repair` بقدر ما عاد من آياتٍ كانت معلَنةً في الأصل بهذا السبب، وإلا None.

    مقارنةٌ بالأصل لا بالمطلق: كثيرٌ من الفهارس الحيّة يحمل عدّاداً تاريخيّاً لا يُعاد بناؤه من ترويستها
    (‏إسقاطٌ كاملٌ قيد الإصلاح، heard_pin، دمجٌ قديم)، فالمساواةُ المطلقة (‏`gap_reason_count_error`) تردّها كلَّها
    ردّاً كاذباً. والقاعدةُ هنا تمسك العطبَ نفسَه دون غيره:
      عدّادُ المرشّح ≤ عدّادُ الأصل − ما عاد من معلَنِ الأصل قيد الإصلاح + ما غاب حديثاً.
    وقع (‏noah_warsh d643f291 · 2026-11-20): عادت 5:20 و5:36 المعلَنتان قيد الإصلاح فبقي العدّاد 6 ونقص عذرُ البتر.
    بلا أصلٍ لا حكم (‏None). تشديدٌ لا إرخاء: لا يمسّ source_truncated ولا عتبةَ 5٪ ولا شرطاً قائماً."""
    if not isinstance(parent, dict):
        return None
    def _by(x):
        m = x.get("missing") if isinstance(x.get("missing"), dict) else {}
        return int((m.get("byReason") or {}).get("timing_under_repair", 0) or 0)
    def _have(x):
        return {str(e.get("ayahId")) for e in (x.get("entries") or []) if isinstance(e, dict)}
    hc, hp = _have(idx), _have(parent)
    ptr = parent.get("transform") if isinstance(parent.get("transform"), dict) else {}
    pg = ptr.get("truncatedGaps") if isinstance(ptr.get("truncatedGaps"), dict) else {}
    tur_p = {f"{k}:{a}" for k, rec in pg.items() if isinstance(rec, dict)
             and rec.get("reason") == "timing_under_repair" for a in (rec.get("absent") or [])}
    back_tur = len((hc - hp) & tur_p)
    newly_missing = len(hp - hc)
    cap = _by(parent) - back_tur + newly_missing
    if back_tur and _by(idx) > cap:
        return (f"⛔ byReason.timing_under_repair = {_by(idx)} وكان في الأصل {_by(parent)} وعاد من معلَنه {back_tur}"
                f" (‏الحدّ {cap}) — العائدُ طُرح من سببٍ غيرِ سببه")
    return None


def declared_truncated_gaps(idx, surah, end_ref_words=None):
    """هل تُعالج السورةُ الموسومةُ بالبتر بحجبِ **آياتٍ غائبةٍ في وسطها** معلَنةً بدليلٍ لكلّ آية؟

    ⭐ أمرُ المالك 2026-10-31 (cmsg_01SnWBBbg8UvScqE3YMKdPHaAmmNARSqWMUt85wRaf6dSw):
    «إن كنتم ترون طريقة أفضل من الإسقاط فطبّقوه وصحّحوا القاعدة». كانت القاعدة (2026-10-02):
    البترُ في أوّل السورة أو آخرها يُعلَن، وفي الوسط تُلغى السورةُ كلُّها. والجديد: تُحذف
    مداخلُ الآيات الغائبة **وحدَها** وتُعلَن بسببها، وتبقى سائرُ مداخل السورة بحدودها كما هي.
    وهو بابٌ ثالثٌ **أضيقُ** من البابين القائمين (لا يُرخي أيّاً منهما ولا عتبةَ 5٪ ولا حارساً آخر):
      ① `transform.truncatedGaps[س].absent` غيرُ فارغ، أعدادٌ صحيحةٌ فريدةٌ، لا تشمل الأولى ولا الأخيرة
         (تلك حالتا الصدر والذيل) و`reason` يطابق الرمز (‏source_truncated أو timing_under_repair)
      ② عددُها ≤ ربع آيات السورة، وإلا فالإسقاطُ الكامل
      ③ مداخلُ السورة = كلُّ آياتها ناقص absent بالضبط
      ④ absent ⊆ `missing.ids` و`byReason[مفتاحُ الرمز]` يعدّها (‏source_truncated أو timing_under_repair)
      ⑤ لكلّ آيةٍ غائبةٍ دليلٌ `{"method": ctc_window|whisper, "detail": نصّ قياس}` في `evidence`
         ⭐ ومع `TIMING_UNDER_REPAIR` يلزمها أيضاً `heard = {witness, runId, text}` (‏دليلُ سماعِ صوتِ غيرها)
         ⭐ ودليلُ «نهاية المدخل» (‏`kind = "end"`، مع TIMING_UNDER_REPAIR وحدَه) يُعاد التحقّقُ من مضمونه هنا بدالّة
            `timing_repair.end_record_error` على شاهدَيه المكتوبَين (‏بصمةُ الصوت · W_K · `_span_ok` · نصٌّ ليس من الآية)
      ⑥ `transform.op` يحمل `declare_gap:س` ومعه `reasonCode` من `GAP_REASON_CODES` (‏رمزان لا ثالث) و`reasonUser`
    """
    try:
        surah = int(surah)
    except (TypeError, ValueError):
        return False, "رقم السورة غير صالح"
    if not 1 <= surah <= len(_AYAH_COUNTS):
        return False, "رقم السورة خارج المصحف"
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    rec = ((tr or {}).get("truncatedGaps") or {}).get(str(surah))
    count = _AYAH_COUNTS[surah - 1]
    if not isinstance(rec, dict):
        return False, "لا إعلانَ حجبٍ وسطيّ في الترويسة"
    code, user = surah_declaration(tr, surah)
    reason_key = GAP_REASON_CODES.get(code)
    if reason_key is None:
        return False, "النقصُ غيرُ معلَنٍ للمستخدم (declare_gap + SOURCE_TRUNCATED|TIMING_UNDER_REPAIR + reasonUser)"
    absent = rec.get("absent")
    if (not isinstance(absent, list) or not absent
            or any(type(a) is not int for a in absent)
            or len(set(absent)) != len(absent)
            or rec.get("reason") != reason_key):
        return False, f"إعلانُ الحجب الوسطيّ غيرُ سويّ: {rec}"
    if min(absent) < 2 or max(absent) > count - 1:
        return False, "الحجبُ يشمل أولى السورة أو آخرتها — ذاك بابُ الصدر/الذيل لا الوسط"
    if len(absent) * 4 > count:
        return False, f"المحجوب {len(absent)} يتجاوز ربع آيات السورة ({count}) — الإسقاطُ الكامل"
    if ((tr or {}).get("truncatedTail") or {}).get(str(surah)):
        return False, "السورةُ تعلن ذيلاً مبتوراً وحجباً وسطيّاً معاً — بابان لا يجتمعان"
    have = sorted(int(str(e.get("ayahId")).split(":")[1]) for e in (idx.get("entries") or [])
                  if str(e.get("ayahId") or "").split(":", 1)[0] == str(surah))
    want = [a for a in range(1, count + 1) if a not in set(absent)]
    if have != want:
        return False, f"مداخلُ السورة ({len(have)}) ليست كلَّ آياتها ناقص المحجوبة ({len(want)})"
    miss = idx.get("missing") or {}
    ids = set(miss.get("ids") or [])
    if not {f"{surah}:{a}" for a in absent} <= ids:
        return False, "وسمُ الاكتمال لا يعدّ المحجوبةَ كلَّها غائبة"
    if int((miss.get("byReason") or {}).get(reason_key, 0)) < len(absent):
        return False, f"byReason.{reason_key} لا يعدّ المحجوبة"
    ev = rec.get("evidence")
    for a in absent:
        e = ev.get(f"{surah}:{a}") if isinstance(ev, dict) else None
        if (not isinstance(e, dict) or e.get("method") not in ("ctc_window", "whisper")
                or not str(e.get("detail") or "").strip()):
            return False, f"لا دليلَ قياسٍ للآية {surah}:{a} (method + detail)"
        if code == "TIMING_UNDER_REPAIR" and not heard_evidence_ok(e):
            return False, f"لا دليلَ سماعٍ للآية {surah}:{a} (heard: witness + runId + text)"
        if "kind" in e:
            if code != "TIMING_UNDER_REPAIR":
                return False, f"دليلٌ بنوعٍ (kind) للآية {surah}:{a} لا يكون إلا مع TIMING_UNDER_REPAIR"
            import timing_repair                                      # noqa: PLC0415
            why = timing_repair.end_record_error(idx, surah, a, e, end_ref_words)
            if why:
                return False, f"دليلُ نهاية المدخل للآية {surah}:{a} مردود: {why}"
    declared = set()
    for m in re.findall(r"declare_gap:([\d,\s]+)", str(tr.get("op") or "")):
        declared |= {int(x) for x in re.findall(r"\d+", m)}
    if surah not in declared or not user:
        return False, f"النقصُ غيرُ معلَنٍ للمستخدم (declare_gap + {code} + reasonUser)"
    return True, (f"حجبٌ وسطيٌّ معلَنٌ بدليلٍ لكلّ آية: {sorted(absent)} من {count} "
                  f"بسبب {reason_key} وحدودُ الباقي لم تُمسّ")


def registered_source_remediation(idx, riwaya, reciter, surah, overrides=None):
    """تحقّق أن السورة المبتورة أُعيد بناؤها على بديلٍ مسجّل كاملٍ بعينه.

    هذا ليس تجاوزاً لحكم البتر: لا يُعفي إلا السورة نفسها، للقارئ والرواية
    نفسيهما، عندما تشير **كل آياتها** إلى ملف البديل المسجّل. أي نقصٍ أو
    اختلافٍ في الرابط يبقي حارس البتر مغلقاً.
    """
    try:
        surah = int(surah)
    except (TypeError, ValueError):
        return False, "رقم السورة غير صالح"
    if not 1 <= surah <= len(_AYAH_COUNTS):
        return False, "رقم السورة خارج المصحف"

    if overrides is None:
        try:
            overrides = json.loads(SOURCE_OVERRIDES.read_text(encoding="utf-8"))
        except Exception as ex:                       # noqa: BLE001
            return False, f"تعذّرت قراءة سجل بدائل المصدر: {ex}"
    if not isinstance(overrides, list):
        return False, "سجل بدائل المصدر ليس قائمة"

    matches = [
        row for row in overrides if isinstance(row, dict)
        and str(row.get("riwaya") or "") == str(riwaya)
        and str(row.get("reciter") or "") == str(reciter)
        and str(row.get("surah") or "") == str(surah)
    ]
    if len(matches) != 1:
        return False, f"لا يوجد بديل مسجّل وحيد ({len(matches)})"
    sys.path.insert(0, str(HERE.parent / "ci_fleet"))
    from source_registry import registered_source
    try:
        row = registered_source(riwaya, reciter, surah, overrides)
    except (ValueError, TypeError) as ex:
        return False, str(ex)

    entries = [e for e in (idx.get("entries") or [])
               if str(e.get("ayahId") or "").split(":", 1)[0] == str(surah)]
    expected_ids = {f"{surah}:{ayah}" for ayah in range(1, _AYAH_COUNTS[surah - 1] + 1)}
    got_ids = {str(e.get("ayahId") or "") for e in entries}
    if len(entries) != len(expected_ids) or got_ids != expected_ids:
        return False, (f"تغطية البديل غير كاملة: {len(entries)}/"
                       f"{len(expected_ids)} بمدخلات فريدة صحيحة")
    expected_ref = row["url"]
    wrong = [e.get("fileRef") for e in entries if e.get("fileRef") != expected_ref]
    if wrong:
        return False, f"{len(wrong)} مدخلاً لا يشير إلى ملف البديل المسجّل"
    if row.get("audio_sha256"):
        sys.path.insert(0, str(HERE))
        from index_fields import IndexFieldError, full_shas
        try:
            shas = full_shas(idx)          # قائمةٌ أو نصُّ قائمة؛ والمعطوبةُ تُسمّى لا تُحسب «لا تطابق»
        except IndexFieldError as ex:
            return False, f"audioSha256 معطوبة في الفهرس: {ex}"
        if shas[surah - 1] != row["audio_sha256"]:
            return False, "بصمة صوت السورة لا تطابق المصدر المسجّل"
    return True, f"{surah}:1–{surah}:{len(expected_ids)} على {expected_ref}"


def parse_frozen(text):
    """نصّ القائمة ← {المفتاح: بصمته}."""
    out = {}
    for raw in (text or "").splitlines():
        row = raw.split("#")[0].strip()
        if not row:
            continue
        parts = row.split()
        if parts:
            out[parts[0]] = parts[1] if len(parts) >= 2 else ""   # مفتاحٌ بلا بصمة يبقى مجمَّداً
    return out


def frozen_keys():
    """القائمة من **المرآة المحلية** — للقراءة السريعة وللأدوات التي لا تكتب."""
    return parse_frozen(FROZEN.read_text(encoding="utf-8") if FROZEN.exists() else "")



def _is_missing(ex):
    """(صيد 2026-10-09) هل الاستثناءُ «المفتاح غير موجود» بالرمز لا بالنصّ؟

    فحصُ `"404" in str(ex)` يلتقط أيَّ نصٍّ فيه 404 (اسمُ مفتاح أو مسارٌ)
    فيُعدّ خطأٌ آخر غيابَ القائمة ويُكتب فوقها. الرمزُ من `response` هو الحكم."""
    code = str(((getattr(ex, "response", None) or {}).get("Error") or {}).get("Code", ""))
    return code in ("NoSuchKey", "404", "NotFound")


def load_frozen(cl, bucket):
    """(القاموس، النصّ، ETag) من **الدلو** — مصدرُ الحقيقة الوحيد (D-075).

    ⛔ **ولا يُقرأ من الشجرة المحلية عند التعذّر:** قائمةٌ في مستودعٍ يُنسخ
    يدوياً تحرس ما دام الكاتب على هذا الجهاز ولا تحرس شيئاً خارجه — وقد وقع:
    جُمّد `akri_qalun` الساعة 05:03، ثمّ رفعه الأسطول 05:21 لأن نسخته من
    القائمة آخر تعديلها 01:45. فالحارس عمل بأمانةٍ على قائمةٍ قديمة.
    ⇒ فمن تعذّر عليه قراءتها من الدلو **يقف ولا يُرقّي**: حارسٌ يقرأ نسخةً
    قديمة أسوأ من حارسٍ يعلن عجزه.
    """
    try:
        got = cl.get_object(Bucket=bucket, Key=FROZEN_KEY)
        text = got["Body"].read().decode("utf-8")
        return parse_frozen(text), text, got.get("ETag")
    except Exception as ex:                           # noqa: BLE001
        if _is_missing(ex):
            return {}, "", None                       # أول كتابة
        raise SystemExit(f"⛔ تعذّرت قراءة قائمة التجميد من الدلو: {ex}")


def put_frozen(cl, bucket, text, etag):
    """كتابةٌ شرطية للقائمة — من سبق فاز، ومن تأخّر أعاد القراءة."""
    kw = {"Bucket": bucket, "Key": FROZEN_KEY, "Body": text.encode("utf-8"),
          "ContentType": "text/plain; charset=utf-8"}
    if etag:
        kw["IfMatch"] = etag
    cl.put_object(**kw)
    FROZEN.write_text(text, encoding="utf-8")         # المرآة المحلية بعدها
    return len(text.encode("utf-8"))


def freeze(cl, bucket, target, sha, note):
    """يضيف المفتاح المرقّى إلى القائمة **على الدلو** ثمّ يحدّث المرآة."""
    line = TAB.join([target, sha, "# " + note])
    for _try in range(5):
        _keys, text, etag = load_frozen(cl, bucket)
        body = (text.rstrip(chr(10)) + chr(10) if text.strip() else "") + line + chr(10)
        try:
            put_frozen(cl, bucket, body, etag)
            return line
        except Exception as ex:                       # noqa: BLE001
            if "PreconditionFailed" in str(ex) or "412" in str(ex):
                time.sleep(0.4)
                continue
            raise
    raise SystemExit("⛔ تعذّر تحديث قائمة التجميد على الدلو")


def unfreeze(target, reason):
    """يرفع التجميد عن مفتاح — **بابٌ معلوم لا استثناء**.

    ⚠️ تنبيه github-12 وقد أخذتُ به: التجميد يمنع الكتابة فوق المُتقَن، **وهو
    نفسه يمنع تصحيحه** إن ظهر فيه عيبٌ بعد ساعة (وقع الليلة: سورٌ مبتورة عند
    المصدر بُنيت فهارسها عليها وحملت `MATCH`). فتجميدٌ بلا باب رفعٍ معلوم
    **يحرس الخطأ كما يحرس الصواب**.

    والباب هنا: سطرٌ يُشطب من `frozen.txt` (لا يُحذف — يبقى شاهداً مشطوباً)،
    وسطرٌ في `PROMOTIONS.md` **بسببه**. ولا يُرفع تجميدٌ بلا سبب مكتوب.
    """
    if not reason:
        raise SystemExit("⛔ لا يُرفع تجميدٌ بلا سبب مكتوب")
    cl, bucket = s3()
    # ردُّ 412 يعني أنّ غيرنا كتب القائمة بين قراءتنا وكتابتنا (وقع 2026-09-27 21:35Z)
    # ⇒ نعيد القراءة ونعيد الشطب على النسخة الجديدة كما يفعل `freeze`، لا نسقط.
    for _try in range(5):
        _keys, text, etag = load_frozen(cl, bucket)
        lines = text.splitlines()
        hit = False
        for i, raw in enumerate(lines):
            if raw.split("#")[0].strip().split()[:1] == [target]:
                lines[i] = "# رُفع " + time.strftime("%Y-%m-%d %H:%M") + " · " + reason + chr(10) + "# " + raw
                hit = True
        if not hit:
            raise SystemExit(f"⛔ {target} ليس في قائمة التجميد")
        try:
            put_frozen(cl, bucket, chr(10).join(lines) + chr(10), etag)
            break
        except Exception as ex:                       # noqa: BLE001
            if "PreconditionFailed" in str(ex) or "412" in str(ex):
                time.sleep(0.4)
                continue
            raise
    else:
        raise SystemExit("⛔ تعذّر تحديث قائمة التجميد على الدلو")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(chr(10) + "**رفعُ تجميد** " + time.strftime("%Y-%m-%d %H:%M")
                + " · `" + target + "` — " + reason + chr(10))
    print(f"🔓 رُفع التجميد عن {target} — {reason}")


def reports():
    """كل الأحكام المكتوبة في `state/` — والملفّ قد يحمل حكماً أو قائمة أحكام."""
    for path in sorted(STATE.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as ex:                       # noqa: BLE001
            print(f"⚠️ تعذّرت قراءة {path.name}: {ex}")
            continue
        for rep in (data if isinstance(data, list) else [data]):
            if isinstance(rep, dict) and rep.get("key"):
                yield path.name, rep


def _min_sample(ceiling, conf=0.95):
    """أصغرُ حجمِ عيّنةٍ يمكن أن ينزل حدُّها الأعلى تحت العتبة عند صفر أعطاب.

    ‏`1 − (1−ثقة)^(1/ن) < عتبة` — أي قاعدةُ الثلاثة الدقيقة مقلوبة. وعند
    عتبة 5% وثقة 95% تعطي **ن ≥ 59**. ورقمٌ مشتقٌّ لا مختار: من غيّر العتبة
    تحرّك الحدُّ معها بلا أن ينسى أحدٌ تحديثه.
    """
    import math
    n = math.log(1 - conf) / math.log(1 - ceiling)
    return int(math.ceil(n))


OWNER_DROP_APPROVALS = ROOT / "ops" / "OWNER_DROP_APPROVALS.json"
# مطابقٌ حرفياً لبادئة سطر القرار في run.py (`structural`).
DROP_DECISION_PREFIX = "سورٌ محذوفةٌ **بإعلانٍ وسبب**"


def load_drop_approvals(path=None):
    """اعتمادات المالك لإسقاط سورٍ بعينها: `{المفتاح: frozenset(السور)}`.

    الملف قائمة JSON، وكلُّ سطرٍ: `{"key": نص, "surahs": [1..114], "rule_ref": نص,
    "attempts": [نص, ...]}`. ما نقص حقلاً أو فسد نوعُه يُهمل، والملف المفقود
    أو التالف يعني `{}`. اعتمادان لمفتاحٍ واحد يُجمعان.
    """
    path = Path(path) if path else OWNER_DROP_APPROVALS
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return load_drop_approvals_rows(rows)


def load_drop_approvals_rows(rows):
    """يُرشّح أسطر الاعتماد الصحيحة (انظر `load_drop_approvals`)."""
    if not isinstance(rows, list):
        return {}
    out = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        key, surahs = r.get("key"), r.get("surahs")
        ref, att = r.get("rule_ref"), r.get("attempts")
        if not (isinstance(key, str) and key.strip()):
            continue
        if not (isinstance(surahs, list) and surahs
                and all(type(x) is int and 1 <= x <= 114 for x in surahs)):
            continue
        if not (isinstance(ref, str) and ref.strip()):
            continue
        if not (isinstance(att, list) and any(isinstance(x, str) and x.strip() for x in att)):
            continue
        out[key] = out.get(key, frozenset()) | frozenset(surahs)
    return out


def drop_approval_refs(key, path=None):
    """مراجع القواعد (`rule_ref`) للاعتمادات الصحيحة لهذا المفتاح — للسجلّ فقط."""
    try:
        rows = json.loads(Path(path or OWNER_DROP_APPROVALS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    one = lambda r: load_drop_approvals_rows([r])  # noqa: E731
    return [r["rule_ref"] for r in rows if isinstance(r, dict) and r.get("key") == key
            and one(r)] if isinstance(rows, list) else []


def _approved_ayah_ids(ayahs):
    """معرّفات آياتٍ معتمدة صحيحة الشكل، أو `None` إن فسد الصفّ.

    الشرط: كلُّ سورةٍ يمسّها الصفّ تُعتمد منها آياتٌ تكوّن طرفاً متّصلاً من أولها
    (1..k) أو من آخرها (k..n)، وأقصرَ من السورة كلّها (وإلا فهي إسقاطٌ للسورة).
    """
    if not (isinstance(ayahs, list) and ayahs):
        return None
    by_surah = {}
    for x in ayahs:
        if not isinstance(x, str) or x.count(":") != 1:
            return None
        s, a = x.split(":")
        if not (s.isdigit() and a.isdigit()):
            return None
        s, a = int(s), int(a)
        if not (1 <= s <= len(_AYAH_COUNTS) and 1 <= a <= _AYAH_COUNTS[s - 1]):
            return None
        by_surah.setdefault(s, set()).add(a)
    for s, got in by_surah.items():
        n = _AYAH_COUNTS[s - 1]
        k = len(got)
        if k >= n:
            return None
        if got != set(range(1, k + 1)) and got != set(range(n - k + 1, n + 1)):
            return None
    return frozenset(f"{s}:{a}" for s, got in by_surah.items() for a in got)


def load_drop_ayah_approvals(path=None):
    """اعتمادات المالك لآياتٍ طرفيّة غائبة: `{المفتاح: frozenset("س:آ")}`.

    الصفّ: `{"key", "ayahs": ["69:52"], "rule_ref", "attempts": [...]}`؛ وما نقص
    حقلاً (المفتاح · rule_ref · attempts غير فارغة) أو لم تكن آياتُه طرفاً متّصلاً
    أقصرَ من السورة يُهمل. الملفّ المفقود أو التالف يعني `{}`.
    """
    try:
        rows = json.loads(Path(path or OWNER_DROP_APPROVALS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(rows, list):
        return {}
    out = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        key, ref, att = r.get("key"), r.get("rule_ref"), r.get("attempts")
        if not (isinstance(key, str) and key.strip()):
            continue
        if not (isinstance(ref, str) and ref.strip()):
            continue
        if not (isinstance(att, list) and any(isinstance(x, str) and x.strip() for x in att)):
            continue
        ids = _approved_ayah_ids(r.get("ayahs"))
        if ids:
            out[key] = out.get(key, frozenset()) | ids
    return out


def approved_drop(rep, approvals):
    """هل «موقوف» هذا لسببٍ واحدٍ فقط: إسقاطٌ معلَنٌ أذن المالك بسوره لهذا المفتاح؟

    يُشترط مجتمعاً: حكمٌ يبدأ بـ«موقوف» · لا فاتل · كلُّ أسطر القرار إسقاطٌ معلَن ·
    `declaredDrops` غير فارغةٍ وكلُّها ضمن المعتمد. وهذا لا يرفع غير شرط الحكم؛
    وباقي الحرّاس (العيّنة · D-068 · المطالع · التعارض · السحب) تعمل بعده كما هي.
    """
    if not isinstance(rep, dict) or not approvals:
        return False
    if not str(rep.get("verdict") or "").startswith("موقوف") or rep.get("fatal"):
        return False
    dec = rep.get("decision")
    if not (isinstance(dec, list) and dec
            and all(isinstance(x, str) and x.startswith(DROP_DECISION_PREFIX) for x in dec)):
        return False
    dd = rep.get("declaredDrops")
    ok = approvals.get(rep.get("key"))
    return bool(isinstance(dd, list) and dd and ok
                and all(type(x) is int for x in dd) and set(dd) <= ok)


def severe_ci(rep):
    """(المعدّل، الحدّ الأدنى، الحدّ الأعلى) من عيّنة الحكم — أو أعلى `None`.

    المجال **عنقودي** يحسبه `index_qa` ويخزّنه في `sample.severe`:
    ‏`[الإصابات، حجم العيّنة، [المعدّل، الأدنى، الأعلى]]`. ولا يُعاد حسابه هنا
    بمجالٍ ثنائيّ بسيط: ذاك **أضيق** من العنقودي فيُنتج قبولاً أوسع مما تحتمله
    البيانات — وهو عين ما تمنعه D-068.
    """
    sample = rep.get("sample") or {}
    severe = sample.get("severe")
    if isinstance(severe, list) and len(severe) == 3 and isinstance(severe[2], list):
        rate, lo, hi = (severe[2] + [None, None, None])[:3]
        return rate, lo, hi
    rate = rep.get("severeRate")
    rate = rate.get("rate") if isinstance(rate, dict) else rate
    return rate, None, None


STATE_PREFIXES = tuple(
    x for x in os.environ.get("R2_STATE_PREFIXES", "qa-state/,state/").split(",") if x)
# ⛔ **بالوسم الصريح وحده**: `source: "ci"` كما نصّ عليه المشرف. ولا يُوسَّع
# إلى «github-actions» وشبهها، فأحكام github-7e نفسها تُكتب بسكربتٍ اسمه
# `ci_run.py` — ولو صُنّفت CI لتوقّفت الترقية كلُّها بحجّة «حكمٌ منفرد».
# والأحكام الحالية كلُّها بلا حقل `source` (65 ملفّاً قِستُها) فتبقى أحكامَ إنسان.
# ⛔ **مصادرُ CI الثلاثة — والاسمُ عقدٌ لا زينة.** كلُّها تشغّل **أداةَ 7e نفسها**
#    (`ci_run.py`) فمحرّكُها واحد، وإنما تختلف **بيئةُ التشغيل وملحُ البذرة**:
#      `ci`           → GitHub Actions        → `state/<المفتاح>.audio-ci.json`
#      `cloud-build`  → Cloud Build (D-095)   → `state/<المفتاح>.audio-cb.json`
#    (وملحا `ci` و`ci2` بيئتُهما واحدة وملحُهما مختلف — والملحُ هو ما يشهد.)
# ⛔ ولا يُضاف مصدرٌ رابع إلا بملفٍّ باسمه: **لا يكتب أحدٌ فوق ملفٍّ ليس له**
#    (وقد كلّفنا خلطُ الأسماء ليلةً كاملةً — انظر README البوابة).
# ⛔ والبيئةُ الجديدة **لا تزيد الدليل من نفسها**: `ci_pair_reps` يشترط اختلاف
#    الملح لا اختلاف البيئة — فحكمٌ من Cloud Build بملح `ci` لا يزاوج حكمَ
#    Actions بملح `ci`، ولو اختلفت الآلتان. **اختلافُ الملح يزيد الدليل،
#    واختلافُ المحرّك يُبطل المقارنة** (github-7e).
CI_SOURCES = {"ci", "cloud-build"}

# **أحكامٌ مقروءة سلفاً في الدورة** (أمر المشرف github-5a، 2026-09-03): الراصد يقرأ
# `state/` كاملاً مرةً في أول الدورة ويضعها هنا، فلا يعيد `main` قراءتها لكل
# ترقية (كانت 9 أزواج × 3 دقائق هدراً). ⛔ ولا تُخزَّن بين الدورتين: الراصد
# يمحوها في آخر الدورة، فلا يُبنى حكمٌ على قراءةٍ أقدم من دورة.
REPORTS_CACHE = None
READ_FAILED = 0       # عددُ أحكامٍ تعذّرت قراءتُها — يمنع --yes (حكمٌ رافضٌ ضائعٌ يُقرأ قبولاً)


def bucket_reports(cl, bucket):
    """أحكامُ الصوت المكتوبة على **الدلو** — فمصدر الحكم قد يكون خارج الجهاز.

    ⛔ **تُقرأ هنا لا في الراصد وحده:** كان الراصد يرى حكماً على الدلو فيعدّه
    مرشّحاً، ثمّ يستدعي `main` الذي لا يقرأ إلا `state/` المحلي فلا يجد شيئاً
    — مرشّحٌ أبديّ لا يُرقّى ولا يُرفض. ومسار الحكم يجب أن يكون **واحداً**.
    """
    # ⛔ **العطب المقيس (2026-09-04): `try` واحدٌ يلفّ القراءة كلَّها** — فخطأُ
    #    شبكةٍ في ملفٍّ واحدٍ يقطع الحلقة ويُرجع ما جُمع قبله **بلا أن يشتكي**.
    #    وعلى شبكةٍ ضعيفة صار الحكمُ يُبنى على **جزءٍ عشوائيّ**: قُرئ 76 حكماً
    #    وهي 241، **فسقط من التقييم قرّاءٌ يستحقّون الترقية** ولم يظهروا في
    #    قائمة الردّ أصلاً — **غيابٌ يُقرأ رفضاً وهو عمى**.
    #    ⇒ الخطأُ يُعزل في الملفّ الواحد، **ويُعلن العددُ والفشلُ معاً**، ويُعاد
    #    المحاولة. **وقراءةٌ ناقصةٌ لا تُسكَت عنها**: من قرأ بعضاً وحكم على الكلّ
    #    أخطأ في الاتجاه الذي لا يُرى.
    out, failed, seen = [], 0, 0
    for prefix in STATE_PREFIXES:
        try:
            pages = list(cl.get_paginator("list_objects_v2").paginate(
                Bucket=bucket, Prefix=prefix))
        except Exception as ex:                       # noqa: BLE001
            print(f"  ⛔ تعذّر سردُ {prefix}: {ex}")
            continue
        # ⛔ **القراءةُ التسلسليّة كانت عنقَ كلّ دورة**: ‏≈300 ملفٍّ × رحلةٍ
        #    شبكيّةٍ لكلٍّ ⇒ دقائقُ قبل أن تطبع البوابةُ حرفاً واحداً. والملفّات
        #    **مستقلّةٌ تماماً**، فتوازيها بلا خطر. (‏والعميلُ `boto3` آمنٌ
        #    للخيوط ما دام كلُّ خيطٍ يستدعي `get_object` وحده.)
        # ⛔ **العنقُ المقيس (2026-09-04): 1027 ملفَ حكمٍ = 65 م.ب تُنزَّل في
        #    كلّ دورة** — على شبكةٍ ضعيفة تتجاوز القراءةُ عشرَ دقائق، فتصير
        #    البوابةُ نفسُها أبطأَ من كلّ ما تحكم عليه. **والأحكامُ لا تتغيّر:**
        #    حكمٌ كُتب بمفتاحٍ وبصمةٍ لا يُعاد كتابته. ⇒ **ذاكرةٌ محليّةٌ
        #    بمفتاحٍ + `ETag`**: يُنزَّل الجديدُ وحدَه، ويُقرأ الباقي من القرص.
        objs = [(o["Key"], o.get("ETag", "").strip('"'))
                for page in pages for o in page.get("Contents", [])
                if o["Key"].endswith(".json")]
        seen += len(objs)
        cdir = Path(__file__).resolve().parent / "work" / "verdict_cache"
        cdir.mkdir(parents=True, exist_ok=True)

        def _cached(key, etag):
            f = cdir / (hashlib.sha256(f"{key}|{etag}".encode()).hexdigest() + ".json")
            if f.exists():
                try:
                    return json.loads(f.read_text(encoding="utf-8"))
                except Exception:                     # noqa: BLE001
                    pass
            return None

        def _store(key, etag, data):
            f = cdir / (hashlib.sha256(f"{key}|{etag}".encode()).hexdigest() + ".json")
            try:
                f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            except Exception:                         # noqa: BLE001
                pass

        hits = 0
        keys = []
        for key, etag in objs:
            d = _cached(key, etag)
            if d is None:
                keys.append(key)
                continue
            hits += 1
            for rep in (d if isinstance(d, list) else [d]):
                if isinstance(rep, dict) and rep.get("key"):
                    out.append((key, rep))
        _ETAGS = dict(objs)

        def _one(key):
            for attempt in range(3):
                try:
                    return key, json.loads(cl.get_object(
                        Bucket=bucket, Key=key)["Body"].read())
                except Exception:                     # noqa: BLE001
                    if attempt == 2:
                        return key, None
                    time.sleep(1.5 * (attempt + 1))
            return key, None

        with ThreadPoolExecutor(max_workers=16) as pool:
            for key, data in pool.map(_one, keys):
                if data is None:
                    failed += 1
                    continue
                _store(key, _ETAGS.get(key, ""), data)
                for rep in (data if isinstance(data, list) else [data]):
                    if isinstance(rep, dict) and rep.get("key"):
                        out.append((key, rep))
        if hits:
            print(f"  ⚡ أحكامٌ من الذاكرة المحليّة: {hits} · نُزّل {len(keys)}")
    global READ_FAILED  # noqa: PLW0603
    READ_FAILED = failed
    if failed:
        # ⛔ **الرقمُ عند وجود فشلٍ حدٌّ أدنى لا قياس** — ولا يُبنى عليه رفض.
        print(f"  ⚠️ أحكامُ الدلو: قُرئ {len(out)} من {seen} ملفاً · "
              f"**تعذّر {failed}** ⇒ التقييمُ ناقصٌ، والغيابُ ليس رفضاً.")
    return out


# ⛔ **بصمةُ أداةِ الفحص شرطٌ في حكمها** (‏D-175). الإيداعُ `9ffb957` أصلح
#    التبرئةَ الكاذبة، وما قبله لا يشهد. **ولا يُقاس بالزمن**: الساعةُ تكذب
#    (‏فروقُ مناطق، وآلاتٌ تُشغّل نسخةً قديمةً بعد الإصلاح)، **والبصمةُ لا تكذب**.
# ⛔⛔ **عطبٌ مقيسٌ 2026-09-13**: هذا الملفُّ يعيش في `rafiq-align-ci`، وتاريخُ
#    الإيداعَين `9ffb957`/`df25676` **في `QuranRafiq` لا هنا** — فسؤالُ
#    `git log 9ffb957..HEAD` على شجرة هذا المستودع يفشل دائماً (مراجعةٌ
#    مجهولة)، فيبقى `OPENERS_TRUSTED` فارغاً إلى الأبد ويُرفض **كلُّ** فحصِ
#    مطالعَ مهما تجدَّد (‏وقع فعلاً على `darweez`/`akri_qalun` رغم إعادة مسحٍ
#    كاملة). والسندُ الصحيحُ الذي تركه واضعُ `openers_scan.py` بنصّه (تعليقُه
#    فوق `SOURCE_COMMIT` هناك) هو ملفٌّ ثابتٌ **مولَّدٌ سلفاً من تاريخ
#    `QuranRafiq` نفسِه**: `tools/index_qa/openers_trusted.txt` — وهو موجودٌ
#    فعلاً (520 بصمة، جُدِّد 06:19Z اليوم) **ويحوي `df25676` بصريح لفظه**،
#    ولم يكن هذا الملفُّ يقرأه قطّ. ⇒ يُقرأ الآن من مصدره الصحيح.
OPENERS_FIX_COMMIT = "9ffb957"
OPENERS_TRUSTED = set()                # يُملأ من openers_trusted.txt عند أوّل سؤال


LATE_CTC_MIN_TAIL_MS = 6000


def late_ctc_trusted(op):
    """أصدر شاهدَ CTC للمتأخّر مسبارٌ حتميٌّ (‏float32) بذيلٍ ≥6ث؟ — دالّةٌ صِرفةٌ مختبَرة.

    ⛔ الحقلُ يُقرأ كما يكتبه `ctc_opener_probe` (‏«float32-1thread-avx2 · tail 6000»)؛
    وغيابُه أو أيُّ صيغةٍ أخرى ⇒ غيرُ موثوق، فالتبرئةُ الكاذبةُ أغلى من إعادة المسح.
    """
    import re as _re
    s = str((op or {}).get("lateCtcPrecision") or "")
    m = _re.match(r"^float32-1thread-avx2 · tail (\d+)$", s)
    return bool(m) and int(m.group(1)) >= LATE_CTC_MIN_TAIL_MS


def openers_tool_ok(op):
    """أصدر هذا الحكمَ فاحصٌ **بعد** إصلاح التبرئة الكاذبة؟

    ⛔ **والتعذّرُ ليس حكماً في الاتجاهين**: إن تعذّر قراءةُ قائمة الثقة
    (‏ملفٌّ ناقص، أو تشغيلٌ خارج الشجرة) **لا نُبرّئ الأداةَ المجهولة ولا ندين
    الصحيحة** — بل يُمنع الاعتدادُ بالحكم ويُعاد المسح، **فالمسحُ رخيصٌ
    والتبرئةُ الكاذبة غالية**.
    """
    if not isinstance(op, dict):
        return False
    c = str(op.get("commit") or "").strip()
    if not c:
        return False                   # حكمٌ بلا بصمةِ أداةٍ لا يشهد
    global OPENERS_TRUSTED             # noqa: PLW0603
    if not OPENERS_TRUSTED:
        try:
            p = Path(__file__).resolve().with_name("openers_trusted.txt")
            OPENERS_TRUSTED = {ln.strip() for ln in
                               p.read_text(encoding="utf-8").splitlines() if ln.strip()}
            OPENERS_TRUSTED.add(OPENERS_FIX_COMMIT)
        except Exception:              # noqa: BLE001
            OPENERS_TRUSTED = set()
    if not OPENERS_TRUSTED:
        return False                   # تعذّرَ السؤال ⇒ لا اعتداد، ويُعاد المسح
    return len(c) >= 7 and any(len(t) >= 7 and (c.startswith(t) or t.startswith(c))
                                for t in OPENERS_TRUSTED)


def openers_map(reports_iter):
    """أحدثُ فحص مطالع لكل بصمة — شرطٌ **سابقٌ** للعيّنة لا بديلٌ عنها.

    عيّنة 7e العنقودية على `s_alquraishi` **لم تسحب واحداً** من مطالعه الخمسة
    المعطوبة، وفحصُ المطالع أمسك الخمسة في دقائق. ⇒ صنفان من العطب لكلٍّ
    أداتُه: المطالعُ تكشف ما لا تراه العيّنة، والعيّنةُ تقيس ما لا يمسّه
    فحصُ المطالع.
    """
    best = {}
    for _name, rep in reports_iter:
        if str(rep.get("kind") or "").strip().lower() != "openers":
            continue
        sha = rep.get("sha256")
        if not sha:
            continue
        cur = best.get(sha)
        # ‏`openers_scan.py` يكتب زمنه في `at` لا `ts` — فيُقرأ الاثنان.
        if cur is None or _when(rep) > _when(cur):
            best[sha] = rep
    return best


def _when(rep):
    return float(rep.get("ts") or rep.get("at") or 0)


def source_of(rep):
    """مصدرُ الحكم كما يعلنه: `ci` لما تكتبه وظيفة CI، وغيرُه لحكم الإنسان."""
    return str(rep.get("source") or "").strip().lower()


def is_ci(rep):
    return source_of(rep) in CI_SOURCES


def ci_map(reports_iter):
    """أحدثُ حكم CI **لكل بصمة** — شاهدٌ مُعاضِد لا حكمٌ مستقلّ.

    قاعدة المشرف github-f4 (‏2026-09-02): تُرقّى الفهرسُ بحكمين متفقين
    (‏CI و7e ولو بعيّنةٍ أصغر) أو **بحكم 7e وحده**؛ ⛔ ولا ترقية بحكم CI وحده.
    وسببُها أنّ CI يشغّل منهج 7e بلا عينه — فيصلح تعزيزاً ولا يصلح شهادةً
    منفردة، خصوصاً بعد ليلةٍ سقط فيها محرّكٌ كامل عن كونه شاهداً.
    """
    best = {}
    for _name, rep in reports_iter:
        if not is_ci(rep) or not has_audio_sample(rep):
            continue
        sha = rep.get("sha256")
        if not sha:
            continue
        cur = best.get(sha)
        if cur is None or (rep.get("ts") or 0) > (cur.get("ts") or 0):
            best[sha] = rep
    return best


def has_audio_sample(rep):
    """أحكمٌ صوتيٌّ حقيقيّ؟ — **بما في الملفّ نفسه لا بما يقوله عنه غيرُه**.

    ⛔ وجد github-7e على الدلو ملفّاً يُعلن `kind: "audio"` و`source: "ci"`
    وليس فيه عيّنة، بل حقلُ `verdict_file` يشير إلى ملفٍّ آخر — **وذاك الآخر
    حكمٌ بنيويّ بلا عيّنة**. فبوابةٌ تتبع المؤشِّر تحسبه شاهداً صوتياً ثانياً
    لا وجود له: «ثقةٌ مضاعفة بلا دليلٍ مضاعف». ⇒ **المؤشِّر يصف نفسه لا
    موصوفَه**، ولا يُحتسب حكماً إلا ما حمل عيّنته في جوفه.
    """
    if rep.get("verdict_file"):
        return False                       # مؤشِّرٌ لا حكم
    if str(rep.get("kind") or "").strip().lower() in ("structural", "openers",
                                                       "splice-census"):
        # ⛔ **فحصُ المطالع ليس عيّنة** (‏إعلان github-7e): يمرّ على المطالع
        # كلِّها ولا يقيس الحدود الداخلية البتّة. فيصلح شاهداً على **رفضٍ**
        # وحده، ومن عدّه بديلاً عن العيّنة رقّى فهرساً لم تُقَس حدودُه.
        return False
    sample = rep.get("sample")
    if not isinstance(sample, dict) or not sample:
        return False
    rows = sample.get("rows")
    if isinstance(rows, list) and not rows:
        return False                       # عيّنةٌ فارغة ليست عيّنة
    return True


def latest_sampled(reports_iter):
    """أحدثُ حكمٍ **يحمل عيّنة صوتية** لكل مفتاح — لا أحدثُ حكمٍ مطلقاً.

    ⛔ جولةٌ بنيوية (‏`--struct-only`) تكتب تقريراً بلا عيّنة، فيصير «الأحدث»
    حكماً لا يشهد للمحتوى: وقع فعلاً على `huthaify_qalun` فحُجب وحكمُه الصوتي
    مكتوبٌ قبله بدقائق. فالاختيار هنا على **العيّنة لا على الزمن وحده**، ثمّ
    على الزمن بين حاملات العيّنة. والبصمةُ تُقابَل بالكائن الحيّ في البوابة،
    فالحكم القديم على نسخةٍ زائلة يسقط هناك لا هنا.
    """
    best = {}
    for name, rep in reports_iter:
        if not has_audio_sample(rep) or rep.get("band") is not None:
            continue
        if is_ci(rep):
            continue        # شاهدٌ مُعاضِد لا ممثِّل — ‏`ci_map` موضعُه

        key = rep.get("key")
        cur = best.get(key)
        if cur is None or (rep.get("ts") or 0) > (cur[1].get("ts") or 0):
            best[key] = (name, rep)
    return list(best.values())


def corroboration(rep, ci):
    """وصفُ علاقة الحكمين — **متى يكون الاتفاق شهادتين ومتى يكون تكراراً**.

    تنبيه github-7e (‏2026-09-02، وقد أصلح شفرته عليه): بذرةُ العيّنة كانت
    تُشتقّ من هويّة القارئ وحدها، فيسحب هو وCI **الحدود المئتين نفسها**.
    واتفاقُهما حينئذٍ **إعادةُ قياسٍ لا شهادتان**: يكشف التقلّب والعطب العابر،
    ولا يكشف **خطأ المنهج** — إذ يخطئ المساران الخطأ نفسه على الحدود نفسها.
    وبرهانُ الليلة أنّ محرّكاً واحداً برّأ 211 مطلعاً بالغلط، وتكرارُ القياس
    ألفاً يعيد البراءة ألفاً. ⇒ الاتفاق لا يُحتسب إلا باختلاف `sample.seedSalt`،
    والحكمان بمحرّكين مختلفين (`engine`) **لا يُقارَنان** أصلاً.
    """
    a = ((rep.get("sample") or {}).get("seedSalt"), rep.get("engine"))
    b = ((ci.get("sample") or {}).get("seedSalt"), ci.get("engine"))
    bits = []
    if a[0] is not None and a[0] == b[0]:
        bits.append("‏بملحِ بذرةٍ واحد (تكرارُ قياسٍ لا شهادتان)")
    elif a[0] is None or b[0] is None:
        bits.append("‏بملحِ بذرةٍ غير معلوم")
    if a[1] and b[1] and a[1] != b[1]:
        bits.append(f"وبمحرّكين مختلفين ({a[1]} ≠ {b[1]}) — لا يُقارَنان")
    return (" — " + "، ".join(bits)) if bits else ""


def ci_all_map(reports_iter):
    """كل أحكام CI بعيّنتها **لكل بصمة ولكل ملح**: ‏{البصمة: {الملح: أحدثُ حكم}}.

    ‏`ci_map` يعطي أحدث حكمٍ للبصمة، وهذا يعطي أحدث حكمٍ **لكل ملحٍ** — فهو
    ما تُبنى عليه الشهادتان (‏D-090).
    """
    out = {}
    for _name, rep in reports_iter:
        if not is_ci(rep) or not has_audio_sample(rep) or rep.get("band") is not None:
            continue
        sha = rep.get("sha256")
        salt = (rep.get("sample") or {}).get("seedSalt")
        if not sha or not salt:
            continue                       # ملحٌ غير معلوم لا يشهد (القاعدة 3)
        cur = out.setdefault(sha, {}).get(salt)
        if cur is None or _when(rep) > _when(cur):
            out[sha][salt] = rep
    return out


CI_PAIR_SOURCE = "ci-pair"


def ci_pair_reps(reports_iter, human_keys=()):
    """حكمان من CI **متفقان على القبول** بملحي بذرةٍ مختلفين ومحرّكٍ واحد على
    البصمة نفسها ⇒ ممثِّلٌ مركَّب يمرّ بالبوابة كاملةً (‏D-090).

    القاعدة 3 في README تقول: «حكم 7e وحده أو حكمان متفقان، ولا يُحتسب الاتفاق
    شهادتين إلا باختلاف `seedSalt`». ومحرّك CI هو محرّك 7e نفسه (‏`ci_run.py`)،
    فحكمان من CI بملحين مختلفين **عيّنتان مستقلّتان بمنهجٍ واحد** — وهو عين ما
    تطلبه القاعدة. ⛔ **ولا يُركَّب شيء إن كان على البصمة حكمُ CI مخالف بأي
    ملح** (تعارضٌ يُوقف)، ولا لمفتاحٍ له حكمُ إنسانٍ بعيّنة (‏فذاك ممثِّله).

    والممثِّل المركَّب **يحمل الحكمين معه** (‏`corroborated`) ولا يدّعي أنه
    حكمُ إنسان: ‏`source = "ci-pair"`. ويُعاد كلُّ حكمٍ منهما مرشّحاً على حدة
    (بترتيب الأحدث) لأن حرّاس المجال (القاعدتان 6 و7) تقيس **عيّنةً بعينها**:
    عيّنةٌ بمجالٍ صفريّ تُردّ وحدها، وشقيقتُها بمجالٍ حقيقيّ تمرّ بدليلها.
    """
    out = []
    human = set(human_keys)
    for sha, by_salt in ci_all_map(reports_iter).items():
        reps = sorted(by_salt.values(), key=_when, reverse=True)
        if len(reps) < 2:
            continue
        key = reps[0].get("key")
        if key in human:
            continue
        bad = [r for r in reps if r.get("verdict") != ACCEPTED]
        if bad:
            continue                       # الخلاف يُوقف — يُقال في البوابة
        engines = {r.get("engine") for r in reps if r.get("engine")}
        if len(engines) > 1:
            continue                       # محرّكان لا يُقارَنان (القاعدة 3)
        salts = [(r.get("sample") or {}).get("seedSalt") for r in reps]
        runs = [r.get("runId") or (r.get("provenance") or {}).get("run_id") for r in reps]
        pooled = pooled_zero(reps)
        if pooled is not None:
            # **D-092**: زوجٌ كلاهما صفر عطب وكلٌّ ≥ الحد الأدنى المشتق ⇒ ممثِّلٌ واحد
            # بمجالٍ مشترك = قاعدة الثلاثة على المجموع — لا «0.0%» أبداً.
            out.append((f"ci-pair-pooled:{sha[:8]}", dict(
                reps[0], source=CI_PAIR_SOURCE, pooled=pooled,
                sample=dict(reps[0].get("sample") or {}, severe=[0, pooled["n"], [0.0, 0.0, pooled["hi"]]]),
                severeRate={"rate": 0.0, "lo": 0.0, "hi": pooled["hi"]},
                corroborated={"salts": salts, "runs": runs, "engine": next(iter(engines), None), "n": len(reps)})))
            continue
        for r in reps:
            rep = dict(r, source=CI_PAIR_SOURCE,
                       corroborated={"salts": salts, "runs": runs,
                                     "engine": next(iter(engines), None),
                                     "n": len(reps)})
            out.append((f"ci-pair:{sha[:8]}:{(r.get('sample') or {}).get('seedSalt')}", rep))
    return out


def pooled_zero(reps):
    """‏D-092 (إذن المشرف github-5a، 2026-09-03): زوجُ D-090 كلاهما **صفر عطب** وكلُّ
    عيّنةٍ ≥ الحدّ الأدنى المشتقّ (59 عند 5%) ⇒ مجالٌ مشترك بقاعدة الثلاثة على
    المجموع: الحدّ الأعلى = 3/(n1+n2). **والقاعدة 6 باقية لكل حكمٍ منفرد**: عيّنةٌ
    واحدة بمجالٍ صفري تُردّ؛ وعيّنتان مستقلّتان بملحين مجموعُهما 400 حدٍّ بلا عطب
    تقولان «≤ 0.75%» لا «0%». يُرجع {n, hi, parts} أو None."""
    n_min = _min_sample(SEVERE_CEILING)
    parts = []
    for r in reps:
        sv = (r.get("sample") or {}).get("severe")
        if not (isinstance(sv, list) and len(sv) >= 2 and isinstance(sv[1], int)):
            return None
        if sv[0] != 0 or sv[1] < n_min:
            return None
        parts.append(sv[1])
    if len(parts) < 2:
        return None
    n = sum(parts)
    return {"n": n, "hi": 3.0 / n, "parts": parts, "rule": "D-092"}


POOLED_SOURCE = "pooled"


def _cp_upper(m, n, conf=0.95):
    """الحدُّ الأعلى لكلوبر–بيرسون (‏أحاديُّ الجانب) لنسبةٍ ثنائية.

    ⛔ **ولمَ كلوبر–بيرسون لا ويلسون هنا:** التجميع يجمع عيّناتٍ صغيرةً بأعطابٍ
    قليلة، وويلسون تقريبٌ يضيق تحت هذه الحال فيعطي ثقةً ليست في الدليل. وكلوبر
    –بيرسون **محافظ**: يضمن التغطية ولا يدّعيها. ونحن نرقّي على **الحدّ
    الأعلى** (‏D-068) — فالمحافظُ هو الصحيح، والضيقُ الكاذب يُرقّي معيباً.

    ‏`p_hi` هو حلُّ ‏`P(X ≤ m | n, p) = 1 - conf`. يُحسب بالانصاف على دالة
    التوزيع التراكمي (‏بـ`lgamma` فلا ينهار على n كبير). وعند `m = 0` يعطي
    `1 - conf**(1/n)` ≈ `3/n` — **فقاعدة الثلاثة (‏D-092) حالةٌ خاصّةٌ منه لا
    قاعدةٌ أخرى**.
    """
    import math
    if n <= 0:
        return None
    if m >= n:
        return 1.0
    alpha = 1.0 - conf

    def cdf(p):
        if p <= 0.0:
            return 1.0
        if p >= 1.0:
            return 0.0
        tot = 0.0
        for k in range(m + 1):
            lc = (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                  + k * math.log(p) + (n - k) * math.log1p(-p))
            tot += math.exp(lc)
        return tot

    lo, hi = 0.0, 1.0
    for _ in range(200):                    # انصافٌ ثابتُ العدد — لا حلقة مفتوحة
        mid = (lo + hi) / 2.0
        if cdf(mid) > alpha:
            lo = mid
        else:
            hi = mid
    return hi


def pooled_samples(reps, approvals=None):
    """‏**D-098** (إذن المشرف github-5a، 2026-09-03) — تعميمُ D-092 من «الصفر» إلى
    أيّ عددِ أعطاب: عيّناتٌ **مستقلّة** على البصمة نفسها بملوحٍ مختلفة ومحرّكٍ
    واحد تُجمَّع، فالعطبُ المجمَّع `Σm / Σn` وحدُّه الأعلى بكلوبر–بيرسون.

    ⛔ **وشرطُ الاستقلال هو الملح لا المصدر:** عيّنتان بملحٍ واحدٍ من آلتين
    تعيدان القياس نفسه وتضاعفان الثقة **بلا دليل** — «اختلافُ الملح يزيد
    الدليل، واختلافُ المحرّك يُبطل المقارنة» (github-7e). فالمفتاح `seedSalt`،
    والمحرّكُ يجب أن يكون واحداً.

    ⛔ **وكلُّ عيّنةٍ ≥ الحدّ الأدنى المشتقّ** (‏59 عند 5%): التجميعُ يزيد الدليل
    ولا يخلقه، ومن جمع عشرَ عيّناتٍ من عشرةٍ لم يبلغ ما تبلغه عيّنةٌ من مئة —
    لأنّ العيّنة الصغيرة لا تقع على العطب أصلاً (‏القاعدة 7 في README البوابة).

    ⛔ **ومرفوضٌ صريحٌ منفردٌ تقديرُه ≥ العتبة يمنع التجميع كلَّه**: التجميعُ
    يُوسّط، والوسطُ يبتلع رفضاً قائماً على دليله. **والخلافُ يُفصل ولا يُذوَّب.**

    يُرجع `{m, n, rate, hi, parts, salts, engine, rule}` أو `None`.
    """
    n_min = _min_sample(SEVERE_CEILING)
    if approvals is None:
        approvals = load_drop_approvals()
    by_seed, engines, dissent, dropped = {}, set(), [], []
    for r in reps:
        sv = (r.get("sample") or {}).get("severe")
        # ⛔ **هويّةُ العيّنة ملحُها، وللمحلّيّ ملحُه هو مصدرُه.** أداةُ 7e
        #    المحلية تُشغَّل بلا `--seed-salt` فيأتي الملحُ فارغاً، فتُردّ
        #    عيّنتُها بقاعدة «ملحٌ غير معلوم لا يشهد» — **وهي أقوى شهادةٍ
        #    عندنا**. وبذرتُها الافتراضية مختلفةٌ عن بذور CI الممْلوحة بالبناء،
        #    فاستقلالُها قائم. ⇒ يُسمّى ملحُها `local`، ويبقى الفارغُ من مصدرٍ
        #    غيرِ محلّيٍّ **مردوداً كما كان** (‏فهناك الملحُ هو ما يميّز).
        salt = (r.get("sample") or {}).get("seedSalt")
        if not salt and source_of(r) == "local":
            salt = "local"
        if not (isinstance(sv, list) and len(sv) >= 2
                and isinstance(sv[0], int) and isinstance(sv[1], int)):
            return None
        if r.get("fatal"):
            return None                    # خللٌ مؤكَّدٌ في عيّنةٍ منفردة لا يُذوَّب في المتوسّط
        # (صيد 2026-10-09) حكمُ «مرفوض (خلل…» أو «موقوف…» مانعٌ مهما كان معدّلُ
        #    عيّنته الصوتية: سببُه بنيويٌّ أو قرارُ منتَج لا تمحوه عيّناتٌ نظيفة أخرى،
        #    فلا يُذوَّب في المجموع ويبقى الحكمُ للملح الأسوأ.
        _v = str(r.get("verdict") or "")
        if _v.startswith("مرفوض (خلل") or (_v.startswith("موقوف")
                                           and not approved_drop(r, approvals)):
            return None                    # الموقوف المعتمد (إسقاطٌ أذن به المالك) وحده يُستثنى
        if not salt or sv[1] < n_min:
            return None                    # ملحٌ مجهول أو عيّنةٌ دون الحدّ
        est = sv[0] / sv[1] if sv[1] else None
        if r.get("verdict") != ACCEPTED and est is not None and est >= SEVERE_CEILING:
            dissent.append({"salt": salt, "m": sv[0], "n": sv[1], "rate": est,
                            "verdict": r.get("verdict")})
        if r.get("engine"):
            engines.add(r["engine"])
        # ⛔ **D-172 — الهويّةُ البذرةُ الفعلية لا اسمُ الملح.** التسميةُ `local`
        #    أعلاه **وسمٌ يُلصق وقتَ القراءة**، والعيّنةُ سُحبت ببذرة الملحِ
        #    الفارغ. فلو شُغّلت الأداةُ المحلية مرّةً بـ`--seed-salt local`
        #    — وهو أوّلُ ما يخطر لمن قرأ الاسم — لسحبت عيّنةً **مستقلّةً حقاً**
        #    (‏البذرة `sha256(riwaya/reciterId/salt)`، و`.../local` ≠ `.../""`)
        #    وحملت **الاسمَ نفسه**، فتتصادمان على مفتاحٍ واحدٍ فتُطرح إحداهما
        #    صامتة. **والأثرُ أخبثُ من فقدِ شاهد:** `n` ينقص فيتّسع الحدُّ
        #    الأعلى، **فينقلب مقبولٌ ممتنعاً بلا سطرِ تحذير**.
        #    ⇒ الفهرسةُ بـ`sample.seed`، والملحُ يبقى **وصفاً للقارئ**؛
        #    واتّحادُ البذرتين إعادةُ قياسٍ يُبقى أحدثُها (‏وهو الصواب).
        ident = (r.get("sample") or {}).get("seed") or f"salt:{salt}"
        cur = by_seed.get(ident)
        if cur is None or _when(r) > _when(cur):
            if cur is not None:
                # ⛔ لا يُطرح شاهدٌ صامتاً بحال: كلُّ طرحٍ يُطبع بسببه مع الحكم.
                dropped.append({"seed": ident, "salt": salt,
                                "reason": "بذرةٌ متّحدة — إعادةُ قياسٍ، يُبقى أحدثُها"})
            by_seed[ident] = r
        else:
            dropped.append({"seed": ident, "salt": salt,
                            "reason": "بذرةٌ متّحدة — إعادةُ قياسٍ، يُبقى أحدثُها"})
    if len(by_seed) < 2 or len(engines) > 1:
        return None
    parts = [((x.get("sample") or {}).get("severe")) for x in by_seed.values()]
    m = sum(int(x[0]) for x in parts)
    n = sum(int(x[1]) for x in parts)
    rate = (m / n) if n else None
    # ⛔ **D-109 — الخلافُ يُفصل ولا يُذوَّب، وفصلُه بدليلٍ رابعٍ لا بتليين القاعدة.**
    #    الأصلُ أنّ رفضاً صريحاً واحداً يمنع التجميع (‏D-098). ورُفع المنعُ في
    #    حالةٍ واحدةٍ **بشروطٍ أربعةٍ مجتمعة** (قرار المشرف github-5a):
    #      (١) **أربعةُ ملوحٍ فأكثر** — أي أنّ خلافاً واحداً يُقابله ثلاثةُ شهود؛
    #      (٢) **رافضٌ واحدٌ لا أكثر** — الرافضان اتفاقٌ لا شذوذ؛
    #      (٣) **تقديرُ الرافض دون ضِعف التقدير المجمَّع** — فالفرقُ الكبير
    #          **إشارةُ تكتّلٍ حقيقيّ** لا ضجيجَ عيّنة، والنسبةُ عمياءُ عن التكتّل
    #          (‏درسُ `shamrani`: 0.2% نقصاً ومنها سورةٌ كاملة)؛
    #      (٤) **وتناثرُ الأعطاب مشروطٌ قبل ذلك كلِّه** — يُفحص خارج الأداة:
    #          إن تكتّلت أعطابُ الرافض في سورةٍ أو سورتين فهو **عيبٌ موضعيٌّ
    #          حقيقيّ** يُحال إلى مسار الإصلاح، **ولا يُجمَّع أصلاً**.
    #    ⛔ والرافضُ **يُذكر في سطر التجميد شاهدَ خلاف** — فالسكوتُ عنه يجعل
    #       الترقية تُقرأ إجماعاً وهي ليست إجماعاً.
    # ⭐ **D-185 (المشرف github-op، 2026-09-04) — التناثرُ المقيسُ يفصل الخلاف،
    #    والقاعدةُ لا تُصبح لا-رتيبةً فتعاقبَ على كثرة الدليل.**
    #    قِيس الليلة: زيادةُ الملوح على مرشّحٍ حقيقيُّ عطبِه ≈3.6% **تزيد عددَ
    #    الرافضين** — لأن عيّنةَ 200 عند 3.6% تتجاوز 5% بالضجيج وحده مرّةً من
    #    ثلاث. فشرطُ «رافضٌ واحدٌ لا أكثر» يجعل **الدليلَ الأكثرَ أسوأ حالاً من
    #    الأقل**، وهذا انقلابٌ في المعنى لا تشدّدٌ فيه: `bader` (‏3.63% وحدّه
    #    الأعلى 4.76%) و`shaksh` (‏3.63% و4.92%) رُدّا بخمس بذورٍ بعد أن كانا
    #    يمرّان بأربع.
    #    ⛔ **والعتبةُ 5% لم تُمسّ ولا تُمسّ**: الحكمُ يبقى على الحدّ الأعلى
    #    لكلوبر–بيرسون للمجمَّع (‏D-068). الذي رُفع هنا **شرطُ العدد** وحده،
    #    وبديلُه **قياسُ الشرط الرابع من D-109 نفسه داخل الأداة** بدل تركه
    #    للفحص خارجها: التكتّلُ هو المانع، لا كثرةُ الرافضين.
    #    الشروط مجتمعةً: (١) خمسُ بذورٍ فأكثر · (٢) كلُّ رافضٍ دون ضِعف المجمَّع
    #    · (٣) **تناثرٌ مقيس**: أعطابُ العيّنات في ≥10 سور، ونصيبُ أكثرِ سورتين
    #    ≤40% منها — فالتكتّلُ (‏درسُ `shamrani`) يُردّ كما كان.
    def _scatter(rs):
        sev = {"EARLY_START", "LATE_START", "WRONG_AYAH"}
        surs = {}
        for r in rs:
            for row in ((r.get("sample") or {}).get("rows") or []):
                if row.get("verdict") in sev:
                    try:
                        sid = int(str(row.get("aid", "0:0")).split(":")[0])
                    except Exception:                     # noqa: BLE001
                        continue
                    surs[sid] = surs.get(sid, 0) + 1
        tot = sum(surs.values())
        if not tot or len(surs) < 10:
            return None
        top2 = sum(sorted(surs.values(), reverse=True)[:2]) / tot
        return {"surahs": len(surs), "top2Share": top2, "defects": tot}

    scatter = None
    if dissent:
        ok_one = (len(by_seed) >= 4 and len(dissent) == 1 and rate is not None
                  and dissent[0]["rate"] < 2 * rate)
        if not ok_one:
            scatter = _scatter(list(by_seed.values()))
            spread = (scatter is not None and scatter["top2Share"] <= 0.40)
            if not (len(by_seed) >= 5 and rate is not None and spread
                    and all(d["rate"] < 2 * rate for d in dissent)):
                return None
    hi = _cp_upper(m, n)
    if hi is None:
        return None
    out = {"m": m, "n": n, "rate": rate, "hi": hi,
           "parts": [[int(x[0]), int(x[1])] for x in parts],
           "salts": sorted({((x.get("sample") or {}).get("seedSalt")
                             or ("local" if source_of(x) == "local" else "?"))
                            for x in by_seed.values()}),
           "seeds": len(by_seed),
           "engine": next(iter(engines), None),
           "rule": ("D-185" if (dissent and scatter) else
                    ("D-109" if dissent else "D-098"))}
    if dissent:
        out["dissent"] = dissent
    if scatter:
        out["scatter"] = scatter
    if dropped:
        out["dropped"] = dropped
    return out


def sampling_skip_reason(key, reports, holds=(), frozen=()):
    """**هل تستحقُّ هذه البصمةُ عيّنةً صوتيةً جديدة؟** يُرجع سببَ التخطّي أو `None`.

    ⛔ **مصدرٌ واحدٌ للقاعدة** (‏قرار المشرف github-5a، 2026-09-03): كانت هذه
    الشروطُ مكتوبةً في `flood_loop` وغائبةً عن ماسح مسار Cloud Build، فكاد
    يُنفق خمسَ ساعاتِ حوسبةٍ على ستّةِ فهارسَ **مرفوضةٍ بنيوياً بشاهدين**.
    **والقاعدةُ الموجودةُ في أداةٍ والغائبةُ عن أختها ليست قاعدةً — هي عادةُ
    أداة.** ⇒ من أراد أن يُنفق عيّنةً فليسأل هنا.

    ⛔ **والمرفوضُ بنيوياً كالمحجوز تماماً:** `_verdict` يُرجع «خلل بنيوي»
    **قبل أن يُنظر في النسبة أصلاً**، فالبذرةُ لا تمسّ حكمَه البتّة — وعلّتُه
    محتوىً (سورةٌ غائبة · بسملةٌ مبتلعةٌ مؤكَّدة) لا تُصلحها عيّنةٌ أخرى.
    **والعيّنةُ عنقُنا، فلا تُنفَق على حكمٍ معلوم.**
    """
    riw = key.split("/")[1] if key.count("/") >= 2 else ""
    rid = key.split("/")[-1].split(".")[0]
    target = f"timings/{riw}/{rid}.jz"
    if key.startswith("timings-staging/tmp/"):
        return "مفتاحُ تجربة"
    if ".partial" in key:
        return "لقطةٌ جزئية — لا تُرقّى فلا تُقاس"
    if target in set(holds) or key in set(holds):
        return "محجوز"
    if target in set(frozen):
        return "الهدفُ مجمَّد"
    for rep in reports:
        v = str(rep.get("verdict") or "")
        if v.startswith("مرفوض") or rep.get("fatal"):
            return f"مرفوضٌ سلفاً: {v[:60] or 'خلل بنيوي'}"
    return None


def pooled_reps(reports_iter, accepted_keys=()):
    """ممثِّلو **التجميع** (‏D-098): لكلّ بصمةٍ عيّناتُها المستقلّة مجموعةً.

    ⛔ **ولا يُنشأ إلا لمفتاحٍ ليس له ممثِّلٌ مقبولٌ سلفاً**: التجميعُ بابٌ
    للحدّيّ الذي لم يبلغ وحدَه، لا طريقٌ ثانٍ لما مرّ. ومن جمّع ما هو مقبولٌ
    أصلاً أنفق حساباً وضاعف السطور بلا أثر.
    """
    acc = set(accepted_keys)
    by_sha = {}
    for _name, rep in reports_iter:
        if not has_audio_sample(rep) or rep.get("band") is not None:
            continue
        sha = rep.get("sha256")
        if not sha or rep.get("source") == CI_PAIR_SOURCE:
            continue                       # الممثِّلُ المركَّب ليس عيّنةً جديدة
        by_sha.setdefault(sha, []).append(rep)
    out = []
    for sha, reps in by_sha.items():
        base = max(reps, key=_when)
        if base.get("key") in acc:
            continue
        pooled = pooled_samples(reps)
        if pooled is None:
            continue
        rate, hi = pooled["rate"], pooled["hi"]
        # **الحكمُ على الحدّ الأعلى** (‏D-068): يُقبل إن كان الحدُّ دون العتبة،
        # ويُرفض إن بلغ **التقديرُ** العتبة، وما بينهما **حدّيٌّ لا يُرقّى**.
        if hi < SEVERE_CEILING:
            # الممثِّل الموقوف المعتمد يحتفظ بحكمه الصادق، فيمرّ في gate بمسار الإسقاط المعتمد
            verdict = base.get("verdict") if base.get("decision") else ACCEPTED
        elif rate is not None and rate >= SEVERE_CEILING:
            verdict = f"مرفوض (مجمَّع {rate:.1%} ≥ {SEVERE_CEILING:.0%})"
        else:
            verdict = (f"حدّي (مجمَّع {rate:.1%} والحدّ الأعلى {hi:.1%} "
                       f"> {SEVERE_CEILING:.0%})")
        rep = dict(base, source=POOLED_SOURCE, verdict=verdict, pooled=pooled,
                   sample=dict(base.get("sample") or {},
                               severe=[pooled["m"], pooled["n"], [rate, None, hi]]),
                   severeRate={"rate": rate, "lo": None, "hi": hi})
        out.append((f"pooled:{sha[:8]}:{'+'.join(pooled['salts'])}", rep))
    return out


def pooled_map_of(reports_iter):
    """‏{البصمة: ممثِّلُها المجمَّع} — يُمرَّر إلى `gate` ليفصل التعارضَ بالتجميع
    (‏D-111). **يُبنى من كلّ العيّنات لا من المقبولين وحدهم**، فالفاصلُ إنما
    ينفع حيث لم يُقبل بعد."""
    out = {}
    for _name, rep in pooled_reps(list(reports_iter)):
        sha = rep.get("sha256")
        if sha:
            out[sha] = rep
    return out


def sampled_candidates(reports_iter):
    """ممثِّلو الترقية: أحدثُ حكم إنسانٍ بعيّنة لكل مفتاح، ثم أزواجُ CI (‏D-090)
    للمفاتيح التي لا حكمَ إنسانٍ لها، ثم **المجمَّعون** (‏D-098) لما لم يُقبل بعد.
    **مسارٌ واحد** يقرؤه `main` والراصد."""
    everywhere = list(reports_iter)
    humans = latest_sampled(everywhere)
    pairs = ci_pair_reps(everywhere, {r.get("key") for _n, r in humans})
    ok = {r.get("key") for _n, r in (humans + pairs) if r.get("verdict") == ACCEPTED}
    return humans + pairs + pooled_reps(everywhere, ok)


BORDERLINE_CI_HI = 0.06


def ci_borderline_ok(rep, ci):
    """‏D-093 (قرار المشرف github-5a، 2026-09-03): حكمُ CI **حدّي** — تقديرٌ نقطي دون
    العتبة وحدُّه الأعلى ≤ 6% — **لا يناقض** حكمَ 7e مقبولاً بعيّنة كاملة على البصمة
    نفسها؛ يُرقّى بحكم 7e ويُذكر الحدّي في سطر التجميد. أما مرفوضٌ صريح (تقدير
    ≥ العتبة أو خلل بنيوي) فتناقضٌ يمنع. ⛔ ولا يسري على ممثِّل زوج CI (‏D-090/D-092)
    ولا على حكم CI ممثِّلاً — الإنسانُ وحده يغلب الحدّي.
    """
    if is_ci(rep) or rep.get("source") == CI_PAIR_SOURCE:
        return False
    if not str(ci.get("verdict") or "").startswith("حدّي"):
        return False
    if ci.get("fatal"):
        return False
    rate, _lo, hi = severe_ci(ci)
    if rate is None or hi is None or rate >= SEVERE_CEILING or hi > BORDERLINE_CI_HI:
        return False
    rep["ciBorderline"] = {"verdict": ci.get("verdict"), "rate": rate, "hi": hi,
                           "salt": (ci.get("sample") or {}).get("seedSalt"),
                           "runId": ci.get("runId"), "rule": "D-093"}
    return True


def _swallowed_surahs_from(rep):
    """سورُ «البسملة المبتلعة» المؤكَّدةُ في بلاغات حكمٍ صوتيّ — من `fatal` ومن
    صفوف العيّنة. ⛔ **قراءةُ نصٍّ لا استنتاجُ نيّة**: لا يُلتقط إلا ما صرّح
    بالابتلاع وبرقم السورة، فالبلاغُ الغامض لا يُبنى عليه منع."""
    out = set()
    for txt in (rep.get("fatal") or []):
        t = str(txt)
        if "مبتلع" not in t:
            continue
        m = re.search(r"(\d{1,3})\s*:\s*1", t)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 114:
                out.add(n)
    for row in ((rep.get("sample") or {}).get("rows") or []):
        if "مبتلع" not in str(row.get("why") or ""):
            continue
        aid = str(row.get("aid") or "")
        if aid.endswith(":1") and aid.split(":")[0].isdigit():
            n = int(aid.split(":")[0])
            if 1 <= n <= 114:
                out.add(n)
    return out


def shrink_refusal(cl, bucket, target, n_new, allow_shrink=None, reason=None,
                  new_ids=None, key=None, approvals_path=None, idx=None):
    """سببُ الردّ إن كان المرشّحُ أقلَّ مداخلَ من المنشور، وإلا `None`.

    ⛔ تعذّرُ قراءة المنشور القائم يُردّ به لا يُعفى (الغيابُ ليس سلامة)؛ أمّا
    هدفٌ لا وجودَ له أصلاً (أوّلُ نشر) فلا منشورَ يُنقَص."""
    try:
        body = cl.get_object(Bucket=bucket, Key=target)["Body"].read()
    except Exception as ex:                                   # noqa: BLE001
        code = str(getattr(ex, "response", {}).get("Error", {}).get("Code", ""))
        if code in ("NoSuchKey", "404"):
            return None
        return f"تعذّرت قراءةُ المنشور لمقارنة المداخل ({str(ex)[:60]}) — لا ترقية"
    try:
        old_entries = json.loads(gzip.decompress(body).decode("utf-8")).get("entries", [])
        n_old = len(old_entries)
    except Exception as ex:                                   # noqa: BLE001
        return f"المنشورُ لا يُقرأ فهرساً ({str(ex)[:60]}) — لا ترقية"
    if n_new >= n_old:
        return None
    # النقصُ المعتمد بنصّ المالك: كلُّ معرّفٍ مفقودٍ إمّا من سورة إسقاطٍ معتمدةٍ لهذا
    # المفتاح، أو من آياتٍ طرفيّةٍ معتمدة (انظر `load_drop_ayah_approvals`). وإلا يبقى الردّ.
    if new_ids is not None and key:
        try:
            old_ids = {str(e.get("ayahId") or "") for e in old_entries}
            lost = old_ids - {str(x) for x in new_ids}
        except Exception:                                     # noqa: BLE001
            lost = set()
        if lost:
            ok_s = load_drop_approvals(approvals_path).get(key, frozenset())
            ok_a = load_drop_ayah_approvals(approvals_path).get(key, frozenset())
            # ⭐ (2026-11-03 · بأمر المالك cmsg_01SnWBBbg8UvScqE3YMKdPHa21QYwVuq4CRVshugnoQn6a) البابُ الثالث:
            #    آياتٌ وسطيّةٌ محجوبةٌ بدليلٍ لكلّ آية (قاعدة 2026-10-31). يُقبل المفقودُ منها **فقط** إن
            #    اجتازت سورتُه `declared_truncated_gaps` بشروطها الستّة على المرشّح نفسِه وكان ضمن
            #    `absent` المعلَن — وأيُّ نقصٍ غيرُ معلَنٍ بدليل يبقى مردوداً.
            #    (وقع: noah_warsh 54:16-17 حُجبتا بدليل ctc_window فردّهما هذا الحارسُ 6234 < 6236.)
            ok_g = set()
            tr = idx.get("transform") if isinstance(idx, dict) else None
            gaps = tr.get("truncatedGaps") if isinstance(tr, dict) else None
            if isinstance(gaps, dict):
                for s_k, rec in gaps.items():
                    if isinstance(rec, dict) and declared_truncated_gaps(idx, s_k)[0]:
                        ok_g |= {f"{int(s_k)}:{x}" for x in (rec.get("absent") or []) if type(x) is int}
            if all((i in ok_a) or (i in ok_g) or (i.split(":", 1)[0].isdigit()
                                    and int(i.split(":", 1)[0]) in ok_s) for i in lost):
                print(f"  ⚠️ {target}: نقصٌ معتمدٌ بنصّ المالك {n_old}⇒{n_new} — "
                      f"المفقود {len(lost)} مدخلاً: {sorted(lost)[:6]}")
                return None
    if allow_shrink and allow_shrink == target and (reason or "").strip():
        print(f"  ⚠️ {target}: إنقاصٌ مأذونٌ باسمه {n_old}⇒{n_new} — {reason.strip()[:120]}")
        return None
    return (f"المرشّحُ أقلُّ مداخلَ من المنشور ({n_new} < {n_old}) — لا ترقيةَ تُنقص "
            "المنشور إلا بـ`--allow-shrink <الهدف> --reason <السبب>`")


def gate(rep, frozen, prefix, holds=None, override=None, ci_reports=None,
         openers_reports=None, pooled_map=None, approvals=None):
    """(الهدف، سبب الرفض) — والرفض نصٌّ يُطبع، فالصمت ليس قبولاً."""
    target = f"{prefix}timings/{rep.get('riwaya')}/{rep.get('reciterId')}.jz"
    hold = (holds or {}).get(target) or (holds or {}).get(rep.get("key"))
    if hold:
        return target, f"محجوز: {hold}"
    verdict = rep.get("verdict")
    # «موقوف» لإسقاطٍ معلَنٍ أذن المالك بسوره لهذا المفتاح لا يردّه هنا وحده؛ وكلُّ ما
    # بعده (فاتل · عيّنة · مطالع · تعارض · سحب · D-068) يسري عليه كاملاً بلا override.
    if verdict != ACCEPTED and not override and not approved_drop(rep, approvals):
        return target, f"الحكم {verdict!r} لا {ACCEPTED!r}"
    if rep.get("fatal"):
        return target, f"خلل بنيوي: {len(rep['fatal'])}"
    if rep.get("sample") is None:
        return target, "حكمٌ بلا عيّنة صوتية"
    # **فحصُ المطالع شرطٌ مستقلٌّ عن العيّنة** (اقتراح github-7e، وقد قِسنا
    # علّته الليلة): العيّنة العنقودية قد لا تقع على مطلعٍ واحد، فصنفُ
    # «البسملة المبتلعة» قد يمرّ سليماً في مئتي حدٍّ ويكون في خمسة مطالع.
    # فمتى حمل الحكمُ نتيجةَ الفحص الكامل، **يُشترط خلوُّها**؛ وغيابُ الحقل
    # لا يمنع اليوم (لا يُشترط ما لم يُنتج بعد) ويُقال في اللوحة.
    op = (openers_reports or {}).get(rep.get("sha256"))
    inline = rep.get("openers")
    if isinstance(inline, dict) and inline.get("defects"):
        bad = inline.get("defects")
        n_bad = len(bad) if isinstance(bad, list) else bad
        return target, (f"فحصُ المطالع الكامل وجد {n_bad} عطباً — "
                        "لا ترقية حتى يُصلَح المصدر")
    if op is not None:
        # ⛔ **حكمُ أداةٍ معطوبةٍ ليس حكماً** (‏D-175): كان الفاحصُ يبرّئ مطلعاً
        #    سمع فيه «بسم الله» لأنّ سماحةَ الحرف تجعل «بسم» تُطابق «طسم»
        #    (‏مطلعا 26 و28). ⇒ **كلُّ `clean` صدر قبل `9ffb957` لا يشهد
        #    بشيء**، وكلُّ فهرسٍ رُقّي اعتماداً عليه مرّ بشرطٍ لم يُستوفَ.
        #    ⛔ **والعطبُ في اتجاه التبرئة لا يُرى**: الحارسُ الذي يُخطئ بالمنع
        #    يشتكي منه صاحبُه فيُكشف، والذي يُخطئ بالتبرئة **يمرّ صامتاً
        #    ويُسجَّل شهادةَ سلامة**. ⇒ الشرطُ يُقرأ من بصمة الأداة لا من
        #    وجود الملف، فيصير الإصلاحُ **قاعدةً دائمةً لا دفعةً يدوية**.
        if not openers_tool_ok(op):
            return target, (
                "فحصُ المطالع صدر عن أداةٍ سابقةٍ لإصلاح التبرئة الكاذبة "
                f"(‏commit={str(op.get('commit'))[:12]} · D-175) — يُعاد المسح")
        # ⛔ **وحكمُ فاحصٍ لم يسأل عن التأخّر لا يشهد بالسلامة** (‏2026-09-30): قبل حارس
        #    `late` برّأ الفاحصُ 24 بسملةً مبتلعةً عند النفيس. وغيابُ `lateConfirmed` كان
        #    يُقرأ «لا مؤكَّد» فتمرّ الثغرةُ نفسُها بشاهدٍ قديم. ⇒ الحقلُ `late` شرط، و`late`
        #    غيرُ فارغٍ بلا `lateCtcRule` (‏الشاهدُ الثاني لم يجرِ) شرطٌ لم يُستوفَ.
        if "late" not in op:
            return target, ("فحصُ المطالع صدر قبل حارس التأخّر (‏لا حقلَ `late`) — "
                            "لا يشهد ببراءة البسملة المبتلعة، يُعاد المسح")
        if op.get("late") and not op.get("lateCtcRule"):
            return target, (f"فحصُ المطالع وسم {len(op['late'])} مطلعاً متأخّراً ولم يجرِ "
                            "شاهدُ CTC الثاني (‏لا `lateCtcRule`) — يُعاد المسح")
        # ⛔ **وشاهدُ CTC غيرُ الحتميّ لا يُبرّئ** (‏fixV 2026-10-05 · مقيس): المسبارُ المكمَّمُ int8
        #    أعطى للمدخل نفسِه 8023/0.194 ثمّ 7963/0.362 (‏الحرّاز 73)، وذيلُ 1.5ث بتر آخرَ الآية
        #    فأفلت الحارثيّ 89 الصادقَ بثقة 0.0. ⇒ متأخّرٌ لم يؤكَّد لا يشهد بالبراءة إلا من
        #    مسبار float32 بذيلٍ ≥6ث (‏`lateCtcPrecision`)؛ وما سواه يُعاد مسحُه.
        _acq = set(op.get("late") or []) - set(op.get("lateConfirmed") or [])
        if _acq and not late_ctc_trusted(op):
            return target, (f"فحصُ المطالع برّأ {len(_acq)} مطلعاً متأخّراً وشاهدُ CTC الثاني "
                            f"غيرُ حتميّ أو ذيلُه قصير (‏{op.get('lateCtcPrecision') or 'int8 · ذيل 1.5ث'}) "
                            "— يُعاد المسح")
        # **صيغتان لملفّ المطالع** (‏github-7e يقترح `openers.defects`،
        # و`openers_scan.py` عند github-8e يكتب `swallowed`/`tail`/`suspect`)
        # — تُقرآن معاً ولا يُفترض شكلٌ واحد.
        blob = op.get("openers") if isinstance(op.get("openers"), dict) else {}
        hard = list(blob.get("defects") or []) + list(op.get("swallowed") or [])
        # ⛔ **`late` بشاهدَين = مانع** (‏2026-09-30): «سليمٌ» متأخّرٌ عند Whisper **و** CTC يضع
        #    الآيةَ بعد المدخل بـ≥1.5ث (‏ctc_opener_probe). و`late` وحده تنبيهٌ لا يمنع — فالنموذجُ
        #    يُكمل الآيةَ من بعضها. وبه سُدّت ثغرةُ تبرئة بسملات النفيس المبتلعة.
        hard += list(op.get("lateConfirmed") or [])
        # ⛔ **`suspect` كشفٌ بلا تحقّق** — نصّ github-8e: قد يكون هلوسة نموذج
        # (والبسملة أكثرُ عبارةٍ في بيانات التدريب فهي هلوسته المفضّلة، وقد
        # أثبته بتفريغ 15 ثانية كاملة في `deban_qalun` س37). فلا يُبنى عليه
        # منعٌ ولا قبول، ويُعرض عدداً فقط.
        soft = len(op.get("suspect") or []) + len(op.get("tail") or [])
        # ⛔ **D-110 — `suspect` مع تأكيدٍ مستقلٍّ على السورة نفسها = مؤكَّدٌ يمنع.**
        #    `suspect` وحدَه يبقى بلا أثرٍ كما هو (‏قد يكون هلوسةَ نموذج، والبسملةُ
        #    أكثرُ عبارةٍ في بيانات التدريب فهي هلوسته المفضّلة). **لكنّه ليس
        #    ضجيجاً بالضرورة، بل شاهدٌ يُردّ لأنه وحده** — فمتى جاء شاهدٌ ثانٍ
        #    **مستقلٌّ** (‏بلاغُ بسملةٍ مبتلعةٍ في `fatal` حكمٍ صوتيّ) على **السورة
        #    نفسها**، اجتمع الشاهدان فصار العطبُ مؤكَّداً.
        #    وشاهدُه المقيس: `deban_qalun.7d70c3af` — المطالعُ `swallowed=[]` و
        #    `suspect=[37, 67]`، والعيّنةُ الصوتية أكّدت **67:1** بنصٍّ مسموع
        #    («اصْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ تَب»). فالفهرسُ نجا من الترقية
        #    **بحكم الصوت لا بفحص المطالع** — حظٌّ حسنٌ لا تصميم.
        #    ⛔ وهو تشديدٌ لا تليين: لا يُرفع منعٌ قائم، وإنما يُضاف منعٌ لم يكن.
        susp = {int(x) for x in (op.get("suspect") or []) if str(x).isdigit()}
        if susp:
            confirmed = sorted(susp & _swallowed_surahs_from(rep))
            if confirmed:
                return target, (
                    f"بسملةٌ مبتلعةٌ **مؤكَّدةٌ بشاهدين مستقلَّين** في السور "
                    f"{confirmed} — فحصُ المطالع وسمها `suspect` وأكّدها حكمُ "
                    "الصوت (‏D-110)")
        if hard:
            first = hard[0]
            first = (first if isinstance(first, str)
                     else json.dumps(first, ensure_ascii=False))[:90]
            return target, f"فحصُ المطالع وجد بسملةً مبتلعةً متحقَّقة: {first}"
        # ⛔ **الجزئيّ يشهد على الرفض ولا يشهد بالسلامة** (تنبيه github-7e،
        # وقد وجد الثغرة في كاتبه هو): تشغيلةٌ على ستّة مطالع تُخرج ملفاً
        # بالوسم نفسه فتُقرأ شهادةَ سلامة وهي لم تنظر في 106 مطالع.
        # والشرطُ `scope == "full"` لا عددٌ بعينه: قد يخلو فهرسٌ من سورةٍ
        # فيقلّ عدّه وهو كاملُ الفحص.
        if str(op.get("scope") or "").lower() != "full":
            checked = op.get("checked") or (blob or {}).get("count")
            return target, (f"فحصُ المطالع **جزئيّ** (‏scope={op.get('scope')!r}"
                            + (f" · فُحص {checked}" if checked else "")
                            + ") — لا يشهد بسلامة، والشرطُ فحصٌ كامل")
        if op.get("verdict") and op["verdict"] != ACCEPTED:
            return target, f"فحصُ المطالع ردّه: {str(op['verdict'])[:60]}"
        if soft:
            # لا يمنع — لكن يُقال، فالسكوتُ عنه يجعل «مرّ» تُقرأ «لا شيء فيه».
            print(f"  ⚠️ {rep.get('key')}: فحصُ المطالع مرّ، وفيه {soft} "
                  "كشفاً بلا تحقّق (‏suspect/tail) — لا يمنع ولا يُبنى عليه")
    elif openers_reports is not None:
        return target, ("لا فحصَ مطالع على هذه البصمة — وهو شرطٌ سابقٌ "
                        "للعيّنة، والعيّنة لا تضمن الوقوع على مطلعٍ واحد")
    if rep.get("band") is not None:
        return target, f"عيّنة نطاق {rep['band']} — لا تحكم على الفهرس"
    if not rep.get("sha256"):
        return target, "حكمٌ بلا بصمة — أعِد التدقيق"
    if target in frozen:
        return target, ("الهدف مجمَّد — يُرفع بـ`--unfreeze <المفتاح> --reason <السبب>` "
                        "(‏D-183: أمرُ المالك 2026-09-04 — الوكيل يرفعه بنفسه، "
                        "والسببُ المكتوب والسطرُ المشطوب هما الحارس لا يدُ إنسان)")
    # **حكمان لا يتناقضان.** إن وُجد حكمُ CI على **البصمة نفسها** وخالف القبول
    # فالخلافُ يُوقف: اتّفاقُهما شرطُ الترقية حين يوجدان، ولا يُرجَّح أحدهما
    # على الآخر بلا قياسٍ يفصل.
    ci = (ci_reports or {}).get(rep.get("sha256"))
    # (وللممثِّل المركَّب من CI — ‏D-090 — يُشترط اتفاق **كل** أحكام CI على
    #  البصمة بأي ملح، ويُفحص ذلك في `ci_pair_reps` قبل التركيب.)
    # ⛔ **D-111 — التجميعُ فصلٌ، فيسبق إعلانَ التعارض.** «لا ترقية حتى يُفصل»
    #    تطلب **فاصلاً**، والتجميعُ (‏D-098) هو الفاصلُ بعينه: حكمٌ حدّيٌّ من
    #    مئتَي حدٍّ لا يناقض حكماً مقبولاً، **بل يُضاف إليه**. مقيسٌ على
    #    `nabil.c51a9c5b`: ‏7e مقبول 3/200 · ci حدّي 7/200 · ci2 حدّي 9/200
    #    ⇒ المجمَّع **19/600 = 3.17% بحدٍّ أعلى 4.9% ⇒ مقبول** — وكان يُردّ
    #    بـ«تعارض» لأنّ حدَّ ci2 الأعلى 7.2% تجاوز عتبة D-093 (6%).
    #    ⇒ **من ردَّ الدليلَ لأنّ جزءاً منه ضعيفٌ ردَّ الدليلَ كلَّه.**
    # ⛔ **وحدُّه:** لا يسري إن كان في المجموعة **رفضٌ صريح** — `pooled_samples`
    #    يردّه أصلاً (D-098/D-109)، فالخلافُ الحقيقيُّ يبقى موقوفاً.
    if (ci is not None and ci.get("verdict") != ACCEPTED
            and not ci_borderline_ok(rep, ci)
            and (pooled_map or {}).get(rep.get("sha256"), {}).get("verdict") == ACCEPTED):
        ci = None                       # فُصل الخلافُ بالتجميع — لا تعارضَ قائم
    # التعارضُ الناشئ من «موقوف» سببُه الوحيد إسقاطٌ معتمدٌ بنصّ المالك لا خلافٌ في الجودة:
    # يُرفع إن اتّفقت الأحكام الثلاثة (CI والممثِّل والمجمَّع) على سبب الإيقاف نفسِه
    # والسورِ المُسقطة نفسِها، وكان الحدُّ الأعلى المجمَّع دون العتبة (لا تُمسّ العتبة).
    if ci is not None and ci.get("verdict") != ACCEPTED and not ci_borderline_ok(rep, ci):
        _pl = (pooled_map or {}).get(rep.get("sha256"))
        if (_pl is not None and approved_drop(ci, approvals) and approved_drop(rep, approvals)
                and approved_drop(_pl, approvals)
                and ci.get("declaredDrops") == rep.get("declaredDrops") == _pl.get("declaredDrops")):
            _phi = (_pl.get("severeRate") or {}).get("hi") if isinstance(
                _pl.get("severeRate"), dict) else None
            if (isinstance(_phi, (int, float)) and not isinstance(_phi, bool)
                    and _phi == _phi and _phi < SEVERE_CEILING):
                ci = None
    if ci is not None and ci.get("verdict") != ACCEPTED and not ci_borderline_ok(rep, ci):
        return target, (f"تعارضُ حكمين على البصمة نفسها: CI يقول "
                        f"{ci.get('verdict')!r}{corroboration(rep, ci)} — "
                        "لا ترقية حتى يُفصل")
    # **شاهدٌ مسحوب:** حكمٌ صِيغ على براءةٍ سُحبت لا يشهد لشيء. ويُقاس بالزمن
    # لا بالاسم وحده: فمتى وصل حكمٌ بعد لحظة السحب زال الحاجز من نفسه.
    # ⛔ وموضعُه **قبل التجاوز** عمداً: `--override` رأيٌ في العتبة، وهذا
    # طعنٌ في هويّة الدليل — كمطابقة البصمة، لا يُتجاوَز.
    wd = (WITHDRAWN_MAP if WITHDRAWN_MAP is not None else withdrawn()).get(
        rep.get("reciterId"))
    if wd and (rep.get("ts") or 0) < wd[0]:
        when = datetime.datetime.utcfromtimestamp(wd[0]).strftime("%H:%M")
        return target, (f"شاهدٌ مسحوب ({when}Z): {wd[1]} — "
                        f"لا ترقية حتى يصل حكمٌ بعد السحب")
    # **D-068: القبول من الحدّ الأعلى للمجال لا من التقدير.** التقدير النقطي
    # يقول ما رأته العيّنة، والحدّ الأعلى يقول **ما تحتمله**؛ وفهرسٌ قِيس 4.5%
    # ومجاله يبلغ 6.7% قد يكون فوق العتبة حقيقةً. فما بلغ حدُّه الأعلى 5%
    # فأكثر **حدّيّ**: لا يُرقّى ولا يُجمَّد، ويبقى في الإنتاج بحُراس HIGH
    # ويُسجَّل حدّياً كي لا يُقرأ يوماً مقبولاً.
    _rate, _lo, hi = severe_ci(rep)
    if override:
        # **التجاوز يمرّ بالسبب لا بتعديل الحكم** (اقتراح github-7e، وأوافقه):
        # لو كُتب «مقبول» في ملف الحالة لأنّ القرار أُذن به **لصار الملفّ
        # يكذب** — يقول إنّ الفهرس اجتاز عتبةً لم يجتزها، ويقرؤه بعد شهرٍ من
        # لا يعلم بالقرار فيبني عليه. فالحكم يبقى صادقاً، والقرار ظاهراً،
        # وسببه مكتوباً — والثلاثة معاً.
        return target, None
    if hi is None:
        return target, "بلا مجال ثقة في الحكم — D-068 لا تُطبَّق على تقديرٍ نقطي"
    # ⛔ **مجالٌ بعرض صفر ادّعاءُ يقينٍ تامّ من عيّنةٍ محدودة.** وجده github-7e
    # في أداته: المجال محسوبٌ على مستوى العنقود، فإذا انعدم التباين بين
    # العناقيد انهار إلى نقطة — فطُبع «[0.0–0.0]» من 158 حدّاً. **ونحن نرقّي
    # على الحدّ الأعلى**، فصفرٌ كاذبٌ يمرّ حيث يجب أن يمرّ رقمٌ حقيقيّ.
    # وحارسٌ هنا يمسك الصنف كلَّه مهما تغيّرت الأداة.
    if _lo is not None and hi == _lo:
        return target, (f"مجالٌ بعرض صفر [{hi * 100:.2f}–{hi * 100:.2f}] — "
                        "لا يقين تامّ من عيّنة؛ يُعاد حسابه")
    # ⛔ **وعيّنةٌ صغيرة لا تستطيع أن تقول «مقبول» ولو خرجت نظيفة تماماً.**
    # صفرُ أعطابٍ من 200 حدٍّ يعطي حدّاً أعلى 1.5%، ومن 50 يعطي **5.8%**.
    # والحدُّ الأدنى مشتقٌّ لا مختار: أصغرُ ن يجعل الحدّ الأعلى عند صفر أحداثٍ
    # دون العتبة هو ‏`1 − عتبة^(1/ن) < عتبة` (استنتاج github-7e).
    n_min = _min_sample(SEVERE_CEILING)
    n_obs = ((rep.get("sample") or {}).get("severe") or [None, None])[1]
    # ⛔ عددٌ غيرُ صحيح (float أو bool) لا يتخطّى الحدَّ الأدنى؛ والغيابُ (صيغةٌ قديمة) يبقى كما كان.
    if n_obs is not None and (not isinstance(n_obs, int) or isinstance(n_obs, bool) or n_obs < n_min):
        return target, (f"عيّنةٌ من {n_obs} حدّاً لا تُغلق عتبة "
                        f"{SEVERE_CEILING * 100:.0f}% مهما نظفت — "
                        f"الحدّ الأدنى المشتقّ {n_min}")
    import math as _m
    if not (isinstance(hi, (int, float)) and _m.isfinite(hi) and hi < SEVERE_CEILING):
        return target, (f"حدّيّ (D-068): الحدّ الأعلى {hi * 100:.1f}% ≥ "
                        f"{SEVERE_CEILING * 100:.0f}%")
    return target, None


MAX_MISSING_FRAC = float(os.environ.get("GUARD_MAX_MISSING_FRAC", "0.02"))
SEVERE_CEILING = float(os.environ.get("GUARD_SEVERE_CEILING", "0.05"))


CATALOG_KEY = "catalog/reciters.json"
_CATALOG = None


def catalog(cl, bucket):
    """‏{الرواية: {معرّف القارئ: صفّه}} من كتالوج الإنتاج — يُقرأ مرّةً."""
    global _CATALOG                                               # noqa: PLW0603
    if _CATALOG is None:
        try:
            data = json.loads(cl.get_object(Bucket=bucket,
                                            Key=CATALOG_KEY)["Body"].read())
            _CATALOG = {r["id"]: {x["id"]: x for x in r.get("reciters", [])}
                        for r in data.get("riwayat", [])}
        except Exception as ex:                                   # noqa: BLE001
            # ⛔ تعذّرُ القراءة ليس «لا كتالوج»: حارسُ الهويّة يقف ولا يتعطّل صامتاً.
            raise SystemExit(f"⛔ تعذّرت قراءة كتالوج الهويّة ({type(ex).__name__}) — لا ترقية")
    return _CATALOG


def catalog_gate(idx, cat):
    """سببُ رفضٍ من الكتالوج، أو None. **الهويّة تُفحص كما تُفحص الأرقام.**

    وقع فعلاً (‏2026-09-02): وصل `timings-staging/hafs/en.81e7fa6c.jz` تامّاً
    6236/6236 — و`en` **ليس قارئاً**: مداخلُه كلُّها تشير إلى
    `server16.mp3quran.net/shaheen/…` أي صوتِ أحمد خليل شاهين. فلو رُقّي لنُشر
    فهرسٌ باسمٍ لا يعرفه التطبيق، وبقي القارئ الحقيقيّ بلا فهرس. ولا يكشفه
    شيءٌ ممّا نفحص: بنيتُه سليمة وتغطيتُه تامّة وحكمُه الصوتي سيكون ممتازاً
    — **لأن الصوت صحيحٌ والاسم خطأ**.
    """
    return catalog_gate_sources(idx.get('riwaya'), idx.get('reciterId'),
                                catalog_source_refs(idx), idx.get('sourceBySurah') or {},
                                idx.get('audioSha256') or [], cat)


def catalog_source_refs(idx):
    grouped = {}
    for e in (idx.get('entries') or []):
        ref = e.get('fileRef')
        if isinstance(ref, str) and ref.startswith('http'):
            s = e['ayahId'].split(':')[0]
            grouped.setdefault(s, set()).add(ref)
    return {s: sorted(refs) for s, refs in grouped.items()}


def catalog_gate_sources(riwaya, rid, grouped, declared, shas, cat):
    """External sources require explicit per-surah registry URL and full audio SHA.

    The catalog still owns the reader identity. A declaration alone cannot
    make an arbitrary URL or another reader's source pass the identity gate.
    """
    base = ((cat.get(riwaya) or {}).get(rid) or {}).get('base')
    refs = set()
    for s, values in grouped.items():
        for ref in values:
            verified = False
            if base and not ref.startswith(base) and s in declared:
                try:
                    sys.path.insert(0, str(HERE.parent / 'ci_fleet'))
                    from source_registry import registered_source
                    source = registered_source(riwaya, rid, int(s))
                    verified = (declared[s].format(s=int(s)) == ref == source['url']
                                and len(shas) >= int(s)
                                and shas[int(s) - 1] == source.get('audio_sha256')
                                and re.fullmatch(r'[0-9a-f]{64}', str(shas[int(s) - 1])) is not None)
                except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                    verified = False
            if not verified:
                refs.add(ref)
    return catalog_gate_core(riwaya, rid, sorted(refs), cat)


def catalog_gate_core(riwaya, rid, refs, cat):
    """نواةُ حارس الهويّة — تعمل على **حقائقَ مستخرجة** لا على الفهرس كاملاً.

    ولماذا نواةٌ وغلاف؟ لأن الفرز يعيد الحكم كلَّما تغيّر الحاكم، وتنزيلُ
    أربعين فهرساً في كل مرّة يُبطئ الطابور ويثقل الشبكة. فالحقائق تُحفظ عند
    أوّل قراءة، والحكمُ يُعاد منها — **بالمنطق نفسه لا بنسخةٍ ثانية منه**.
    """
    people = cat.get(riwaya) or {}
    if not people:
        return None                            # رواية بلا كتالوج: لا يُحكم
    row = people.get(rid)
    if row is None:
        owner = next((k for k, v in people.items()
                      if refs and v.get("base")
                      and all(r.startswith(v["base"]) for r in refs)), None)
        return (f"معرّفٌ ليس في كتالوج {riwaya}: {rid!r}"
                + (f" — وصوتُه كلُّه لـ{owner!r}" if owner else ""))
    base = row.get("base")
    if base and refs:
        stray = [r for r in refs if not r.startswith(base)]
        if stray:
            return (f"مصدرُ الصوت لا يطابق قاعدة {rid} في الكتالوج: "
                    f"{stray[0][:80]}")
    return None


def facts_of(idx):
    """حقائقُ الفهرس التي يحكم عليها الحارس — تُستخرج مرّةً وتُخزَّن.

    **لماذا؟** الفرز يعيد الحكم كلّما تغيّرت البوابة، وتنزيلُ أربعين فهرساً
    وفكُّ ضغطها في كل مرّة كلّف الطابور **عشر دقائقَ عمياء** لكل تعديل. فما
    يُقرأ مرّةً لا يُعاد تنزيله ما دامت بصمة الكائن (`ETag`) لم تتغيّر —
    والحكمُ يُعاد **من المنطق نفسه** لا من نسخةٍ ثانية منه.
    """
    tr = idx.get("transform")
    return {
        "riwaya": idx.get("riwaya"), "reciterId": idx.get("reciterId"),
        "entries": len(idx.get("entries") or []),
        "refineVersion": idx.get("refineVersion"),
        "ayahCount": idx.get("ayahCount"),
        "missing": idx.get("missing") if isinstance(idx.get("missing"), dict) else None,
        "hasMissing": isinstance(idx.get("missing"), dict),
        "surahs": sorted({e["ayahId"].split(":")[0]
                          for e in (idx.get("entries") or [])}, key=int),
        "transformOp": tr if isinstance(tr, str) else str((tr or {}).get("op") or ""),
        "refs": sorted({e.get("fileRef") for e in (idx.get("entries") or [])
                        if isinstance(e.get("fileRef"), str)
                        and e["fileRef"].startswith("http")}),
        'catalogSourceRefsBySurah': catalog_source_refs(idx),
        'catalogSourceScanVersion': 1,
        'catalogSourceScanEntries': len(idx.get('entries') or []),
        'catalogSourceBySurah': idx.get('sourceBySurah') or {},
        'catalogAudioSha256': idx.get('audioSha256') or [],
        "lowCount": idx.get("lowCount"),
    }


def gate_facts(f, cat=None):
    """حكمُ الحارسين (البنية والهويّة) على **الحقائق** — وهو ما يستدعيه الفرز.

    ⛔ ولا يُكرَّر منطقٌ هنا: `index_gate` نفسه يعمل على فهرسٍ مُعادِ التركيب
    من الحقائق، فما يمرّ من أحدهما يمرّ من الآخر حرفاً.
    """
    fake = {"riwaya": f.get("riwaya"), "reciterId": f.get("reciterId"),
            "refineVersion": f.get("refineVersion"),
            "ayahCount": f.get("ayahCount"),
            "missing": f.get("missing") if f.get("hasMissing") else None,
            "transform": f.get("transformOp"),
            "entries": _fake_entries(f)}
    why = index_gate(fake)
    if why or cat is None:
        return why
    if (f.get('catalogSourceScanVersion') != 1
            or f.get('catalogSourceScanEntries') != f.get('entries')):
        return 'حقائق هوية المصدر قديمة أو جزئية؛ أعد استخراجها من الفهرس كاملاً'
    if 'catalogSourceRefsBySurah' in f:
        return catalog_gate_sources(f.get('riwaya'), f.get('reciterId'),
                                    f['catalogSourceRefsBySurah'], f.get('catalogSourceBySurah') or {},
                                    f.get('catalogAudioSha256') or [], cat)
    return catalog_gate_core(f.get("riwaya"), f.get("reciterId"),
                             f.get("refs") or [], cat)


def _fake_entries(f):
    """مداخلُ صوريّة تحمل **ما يحكم به الحارس فقط**: العدد وحضورُ السور.

    ولا تُستعمل في غير ذلك — فليس فيها أزمنةٌ ولا نطاقات، وأيّ حارسٍ يحتاجها
    يجب أن يعمل على الكائن لا على الحقائق.
    """
    sur = f.get("surahs") or []
    rows = [{"ayahId": f"{s}:1"} for s in sur]
    pad = max(0, int(f.get("entries") or 0) - len(rows))
    filler = sur[0] if sur else "1"
    return rows + [{"ayahId": f"{filler}:2"}] * pad


def gap_excused_ids(idx, claimed):
    """مداخلُ الآيات المحجوبة في الوسط التي يُعفى فقدُها من شرط بقاء المنشور في `inherited_drops`.

    سورةٌ لها حجبٌ وسطيٌّ تجتاز `declared_truncated_gaps` كاملةً، و**ليست من الموروثة الحجب** (‏`claimed`):
    سجلُّ `truncatedGaps` مزوَّرٌ على سورةٍ موروثةِ الحجب لا يُعفي شيئاً."""
    tr = idx.get("transform") if isinstance(idx.get("transform"), dict) else {}
    gaps = tr.get("truncatedGaps") if isinstance(tr.get("truncatedGaps"), dict) else {}
    excused = set()
    for k, rec in gaps.items():
        if str(k) in {str(c) for c in claimed} or not isinstance(rec, dict) or not str(k).isdigit():
            continue
        if declared_truncated_gaps(idx, int(k))[0]:
            excused |= {f"{int(k)}:{a}" for a in rec.get("absent") or []}
    return excused


CHAIN_MAX_DEPTH = 8


def _declared_surahs(tr):
    """السورُ المعلَنةُ غياباً في ترويسةٍ: أرقامُ op=drop_surah ∪ dropSurah (‏كلاهما نصّاً)."""
    op = str(tr.get("op") or "")
    # ما قبل أول «|» فقط: `drop_surah:4,10,37|declare_gap:24` تعلن 4 و10 و37 غياباً؛ و24 حجبٌ وسطيٌّ لا سورةٌ مُسقطة.
    got = set(re.findall(r"\d+", op.split("|", 1)[0])) if op.startswith("drop_surah:") else set()
    ds = tr.get("dropSurah")
    return got | {str(s) for s in (ds if isinstance(ds, list) else [])}


def drop_chain_origin(idx, fetch, max_depth=CHAIN_MAX_DEPTH):
    """يمشي سلسلةَ المنشأ من ترويسة المنتَج إلى **الحيّ الحاليّ** ويُرجع `(live, live_sha, None)` أو `(None, None, سبب)`.

    ⭐ (أمر القائد 2026-11-11) دفعةٌ مبنيّةٌ على مرشّح مسرحٍ مبنيٍّ هو نفسُه على الحيّ يكون `fromKey` فيها المسرحَ
    فكان `inherited_drops` يردّها. هنا تُقبل **بشروطٍ لا تُرخي شيئاً**:
      ١) كلُّ حلقةٍ تُجلب بـ`fetch(fromKey)` وتُطابَق **بصمةُ بايتاتها الكاملة** على `fromSha256` للحلقة التي فوقها (‏لا باسم المفتاح).
      ٢) تنتهي حيث `fromKey == timings/<riw>/<id>.jz` (‏الحيّ)؛ وتطابق المحتوى المجلوب الآن بصمةً — والمقارنةُ ببصمة الحيّ
         الحاليّ يجريها المستدعي (‏`inherited_drops`)، فسلسلةٌ تنتهي عند حيٍّ سابقٍ تُردّ.
      ٣) كلُّ حلقةٍ: الرواية والقارئ نفساهما · مجموعةُ السور المعلَنة غياباً **ثابتةٌ حرفاً** (‏لا يختفي إعلانٌ ولا يُضاف) ·
         `reasonCode`/`reasonUser` ثابتان · وما في `truncatedGaps` لا يختفي ولا يتبدّل سجلُّه نزولاً في السلسلة.
      ٤) العمقُ ≤ max_depth · الدائريةُ تُردّ (‏مفتاحاً أو بصمةً) · والحلقةُ التي لا تُجلب تُردّ.
    ولا يُقبل مفتاحٌ سوى مسرحِ هذا القارئ أو حيِّه."""
    def bad(why):
        return None, None, why
    if not callable(fetch):
        return bad("لا جالبَ لسلسلة المنشأ")
    tr0 = idx.get("transform") if isinstance(idx.get("transform"), dict) else None
    if tr0 is None:
        return bad("ترويسةُ المنتَج بلا transform قاموسيّ")
    riw, rid = idx.get("riwaya"), idx.get("reciterId")
    if not isinstance(riw, str) or not isinstance(rid, str) or not riw or not rid:
        return bad("هويةُ القارئ ناقصةٌ في المنتَج")
    live_key = f"timings/{riw}/{rid}.jz"
    stage_re = re.compile(rf"timings-staging/{re.escape(riw)}/{re.escape(rid)}\.[0-9a-f]{{8}}\.jz")
    declared = _declared_surahs(tr0)
    reasons = (tr0.get("reasonCode"), tr0.get("reasonUser"))
    child, child_tr = idx, tr0
    seen_keys, seen_shas = set(), set()
    for depth in range(1, max_depth + 1):
        key, want = child_tr.get("fromKey"), child_tr.get("fromSha256")
        if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", want if isinstance(want, str) else ""):
            return bad(f"حلقةٌ بلا fromKey/fromSha256 سويّين (العمق {depth})")
        if key != live_key and not stage_re.fullmatch(key):
            return bad(f"حلقةٌ بمفتاحٍ ليس حيَّ هذا القارئ ولا مسرحَه: {key}")
        if key in seen_keys or want in seen_shas:
            return bad(f"سلسلةٌ دائرية عند {key}")
        seen_keys.add(key)
        seen_shas.add(want)
        try:
            body = fetch(key)
        except Exception as ex:                        # noqa: BLE001
            return bad(f"حلقةٌ مفقودةٌ لا تُجلب: {key} ({type(ex).__name__})")
        if not isinstance(body, (bytes, bytearray)) or hashlib.sha256(body).hexdigest() != want:
            return bad(f"بصمةُ محتوى الحلقة المجلوبة لا تطابق fromSha256: {key}")
        try:
            link = json.loads(gzip.decompress(body).decode("utf-8"))
        except Exception:                              # noqa: BLE001
            return bad(f"حلقةٌ غيرُ مقروءة: {key}")
        if not isinstance(link, dict) or (link.get("riwaya"), link.get("reciterId")) != (riw, rid):
            return bad(f"حلقةٌ لقارئٍ أو روايةٍ أخرى: {key}")
        ltr = link.get("transform") if isinstance(link.get("transform"), dict) else None
        if ltr is None:
            return bad(f"حلقةٌ بلا transform قاموسيّ: {key}")
        if _declared_surahs(ltr) != declared:
            return bad(f"مجموعةُ السور المعلَنة غياباً تبدّلت في الحلقة {key}")
        if (ltr.get("reasonCode"), ltr.get("reasonUser")) != reasons:
            return bad(f"reasonCode/reasonUser تبدّلا في الحلقة {key}")
        cg = child_tr.get("truncatedGaps") if isinstance(child_tr.get("truncatedGaps"), dict) else {}
        lg = ltr.get("truncatedGaps") if isinstance(ltr.get("truncatedGaps"), dict) else {}
        if any(k not in cg or cg[k] != v for k, v in lg.items()):
            return bad(f"إعلانُ حجبٍ وسطيّ اختفى أو تبدّل بين الحلقة {key} وما فوقها")
        if key == live_key:
            return link, want, None
        child_tr = ltr
    return bad(f"السلسلةُ أطولُ من {max_depth} حلقاتٍ")


def inherited_drops(idx, parent, parent_sha, owner_approved=frozenset(), chain_fetch=None, parent_approved=None):
    """إعلان غياب موروث فقط؛ لا يقبل إسقاطاً جديداً بحقل dropSurah.

    يلزم الأصل المنشور على كامل بصمته، وغياب السورة فيه مسبقاً، ونفس البيان
    الظاهر للمستخدم، وبقاء جميع مداخله. تغيير op بعد دمج سورة لا يلغي الإعلان.

    `chain_fetch` (اختياريّ): إن كان `fromKey` مسرحاً لا الحيَّ، يُمشى إلى الحيّ بـ`drop_chain_origin`
    ولا يُقبل إلا إن انتهت السلسلةُ ببصمة `parent_sha` ذاتها. بدونه (أو بحلقةٍ واحدة) السلوكُ كما كان حرفاً.
    """
    tr = idx.get("transform") or {}
    values = tr.get("dropSurah") if isinstance(tr, dict) else None
    if not values:
        return set(), None
    if (not isinstance(values, list) or any(type(s) is not int or not 1 <= s <= 114 for s in values)
            or len(values) != len(set(values))):
        return set(), "إعلان الغياب الموروث غير سوي"
    target = f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz"
    _direct = (tr.get("fromSha256") == parent_sha and tr.get("fromKey") == target)
    if (not parent or not re.fullmatch(r"[0-9a-f]{64}", parent_sha or "")
            or (parent.get("riwaya"), parent.get("reciterId")) != (idx.get("riwaya"), idx.get("reciterId"))):
        return set(), "إعلان الغياب الموروث بلا أصل منشور مطابق كامل البصمة"
    if not _direct:
        if chain_fetch is None or tr.get("fromKey") == target:
            return set(), "إعلان الغياب الموروث بلا أصل منشور مطابق كامل البصمة"
        _, _csha, _cwhy = drop_chain_origin(idx, chain_fetch)
        if _cwhy or _csha != parent_sha:
            return set(), ("إعلان الغياب الموروث بلا أصل منشور مطابق كامل البصمة"
                           + (f" — {_cwhy}" if _cwhy else " — السلسلة لا تنتهي بالحيّ الحاليّ"))
    pt = parent.get("transform") or {}
    if not isinstance(pt, dict):
        return set(), "إعلان الغياب في الأصل بلا سبب ظاهر للمستخدم"
    old_declared = set(re.findall(r"\d+", str(pt.get("op") or ""))) if str(pt.get("op") or "").startswith("drop_surah:") else set()
    old_declared |= {str(s) for s in pt.get("dropSurah", [])}
    claimed = {str(s) for s in values}
    old_present = {e["ayahId"].split(":")[0] for e in parent.get("entries", [])}
    present = {e["ayahId"].split(":")[0] for e in idx.get("entries", [])}
    if not claimed <= old_declared or claimed & (old_present | present):
        return set(), "إعلان الغياب الموروث يحاول إسقاط سورة جديدة أو حاضرة"
    # إذن المالك 2026-10-08 23:51Z و2026-10-09 06:24Z: يُورَث إعلانُ الفاسد كالمبتور بالبيان نفسه حرفاً ولا إسقاطَ جديد
    # والحجبُ المؤقّتُ المعلن (‏reasonCode=OTHER) يُورَث كذلك بالبيان نفسه حرفاً — بإذن المالك النصّيّ
    # 2026-11-06 15:09Z («موافق» على تعديل حارس وراثة الحجب) — **بشرطين زائدين**: أن يكون الأصلُ نفسُه
    # إسقاطاً معلناً (‏op=drop_surah) لا وراثةً عن وراثة، وأن يسمّي صفُّ موافقةِ المالك لمفتاح المرشّح
    # (‏OWNER_DROP_APPROVALS.json) و`--allow-truncated` كلَّ سورةٍ موروثة. ولا يُحجب بها شيءٌ جديد.
    # ⭐ (2026-11-14 · موافقة المالك على البطاقة cmsg_01SnWBBbg8UvScqE3YMKdPHaN5z5dBMF64q9kPBzHcNaZh) ورمزُ
    #    `TIMING_UNDER_REPAIR` (‏أمر القائد 2026-11-10) حجبٌ مؤقّتٌ معلنٌ من جنس OTHER، فيُورَث **بالشروط نفسِها حرفاً**
    #    (‏أصلٌ drop_surah · صفُّ موافقةٍ و--allow-truncated لكلّ سورة · البيانُ نفسُه). وكلُّ رمزٍ سواهما يبقى مردوداً.
    # ⭐ (إذن المالك 2026-11-24 t14u «افعل الأفضل… وحاول بكل السبل تسريع الفهرسة»، وأمر القائد بتعديل هذا الحارس):
    #    الوراثةُ عن وراثةٍ **مأذونةٍ في كلّ حلقة** تُقبل: الأصلُ الحيُّ نفسُه نُشر بصفّ موافقةٍ لمفتاح مسرحه
    #    (‏`timings-staging/<riw>/<id>.<sha8 الحيّ>.jz`) يسمّي السورةَ، **والمرشّحُ** له صفُّه كذلك. البيانُ نفسُه حرفاً،
    #    ولا إسقاطَ جديد، ولا فقدَ مداخل — كلُّ ذلك باقٍ كما هو. وبلا صفّ الحيّ يبقى الردُّ كما كان.
    if parent_approved is None:
        try:
            _pk = (f"timings-staging/{parent.get('riwaya')}/{parent.get('reciterId')}."
                   f"{str(parent_sha)[:8]}.jz")
            parent_approved = load_drop_approvals().get(_pk) or frozenset()
        except Exception:                             # noqa: BLE001
            parent_approved = frozenset()
    _chain_ok = (str(pt.get("op") or "").startswith("drop_surah:")
                 or (bool(claimed) and claimed <= {str(s) for s in parent_approved}))
    _hide_ok = (pt.get("reasonCode") in ("OTHER", "TIMING_UNDER_REPAIR")
                and _chain_ok
                and claimed <= {str(s) for s in owner_approved})
    if ((pt.get("reasonCode") not in ("SOURCE_TRUNCATED", "SOURCE_CORRUPT") and not _hide_ok)
            or not pt.get("reasonUser")
            or any(tr.get(k) != pt.get(k) for k in ("reasonCode", "reasonUser"))):
        return set(), "بيان سبب الغياب الموروث مفقود أو تبدل"
    # ⭐ (أمر القائد 2026-11-10 · توريثُ drop_ayahs لإعلان الإسقاط) الأصلُ أن لا يُفقد مدخلٌ منشور. ويُستثنى منه **وحدَه**
    #    المحجوبُ في الوسط: آيةٌ غائبةٌ معلَنةٌ في `truncatedGaps[س].absent` لسورةٍ **ليست من الموروثة** وتجتاز
    #    `declared_truncated_gaps` كاملةً (‏دليلُ كلّ آية · ≤ ربع السورة · لا الأولى ولا الأخيرة · مداخلُها = الآياتُ ناقص المحجوب).
    #    وكلُّ فقدٍ سوى ذلك يُردّ كما كان: ولا يُرخى حارسٌ — فالاستثناءُ مشروطٌ بأشدّ الحُرّاس لا بغيابه.
    lost = {e["ayahId"] for e in parent.get("entries", [])} - {e["ayahId"] for e in idx.get("entries", [])}
    if lost and not lost <= gap_excused_ids(idx, claimed):
        return set(), "إعلان الغياب الموروث مع فقد مداخل منشورة"
    return claimed, None


def index_gate(idx, *, parent=None, parent_sha=None, owner_approved=frozenset(), coded_approved=frozenset(),
               inherited_rows=None, chain_fetch=None):
    """سبب رفض الفهرس نفسه، أو None. **الغياب رفضٌ لا تساهل.**"""
    # ⛔ مراسي voltarostudio (وغيرها من externalAnchors): لا ترقية إلا بشاهدَي
    #    Whisper ضمن 300م.ث. إن غاب الحقل لم يتغيّر سلوك الفهارس القائمة.
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from external_anchor_policy import promotion_block_reason
    _ext = promotion_block_reason(idx)
    if _ext:
        return _ext
    if not idx.get("refineVersion"):
        return "الفهرس بلا أثر صقلٍ في ترويسته — مجهول الجيل فلا يُرقّى"
    miss = idx.get("missing")
    if not isinstance(miss, dict):
        return "الفهرس بلا وسم اكتمال — لا يُرقّى ما لم يُقَس اكتماله"
    _present_bad = gap_declared_present_error(idx)
    if _present_bad:
        return _present_bad
    _reason_bad = gap_reason_shift_error(idx, parent)
    if _reason_bad:
        return _reason_bad
    total = idx.get("ayahCount") or 6236
    count = miss.get("count")
    if count is None:
        return "وسم الاكتمال بلا عدد"
    if count + len(idx.get("entries", [])) != total:
        return f"وسم الاكتمال لا يتّسق: {len(idx.get('entries', []))} + {count} ≠ {total}"
    # **الغيابُ المعلَّل لا يُحسب على عتبة الفقد.** العتبة تحرس من **ضياعٍ لا
    # نعرف سببه**؛ أمّا سورةٌ أُسقطت عمداً لأن مصدرها مبتور (‏`source_truncated`)
    # فهي **قرارٌ مسجَّل** لا فقدٌ مجهول — وحسابُها على العتبة يعاقب الإصلاح:
    # `akri_qalun` بعد إسقاط سورة 24 صار غيابه 2.0% فردّته العتبة، أي أنّ
    # البوابة كانت تفضّل شحن توقيتٍ على صوتٍ ناقص على قبول إسقاطه.
    # **سورةٌ غائبةٌ كلّياً ليست «غياباً قليلاً».** ‏`shamrani` ينقصه 13 مدخلاً
    # (0.2% دون العتبة) — **ومنها سورة 112 كاملةً**. والعتبةُ نسبةٌ، والنسبةُ
    # عمياءُ عن التكتّل: أربعُ آياتٍ متفرّقة عطبٌ صغير، وأربعٌ هي سورةٌ تامّة
    # عطبٌ يراه المستخدم لحظةَ يفتحها. (‏نبّه إليه github-7e، وأمسكه CI صوتياً.)
    # والمُسقَط عمداً بتحويلٍ مسجَّل **يُستثنى**: أثرُه مكتوبٌ في `transform`.
    present = {e["ayahId"].split(":")[0] for e in idx.get("entries", [])}
    # ‏**`transform` يأتي نصّاً أو قاموساً**: كتبه `drop_surah` قاموساً وكتبه
    # github-8e نصّاً — فتُقرأ الصيغتان ولا يُفترض شكلٌ واحد (وقع الافتراض
    # فأسقط الأداة عند أوّل ملفٍّ من صانعٍ آخر).
    tr = idx.get("transform")
    op_txt = tr if isinstance(tr, str) else str((tr or {}).get("op") or "")
    dropped = (set(re.findall(r"\d+", op_txt))
               if op_txt.startswith("drop_surah") else set())
    if not op_txt.startswith("drop_surah") and isinstance(tr, dict) and tr.get("dropSurah"):
        inherited, why = inherited_drops(idx, parent, parent_sha, owner_approved, chain_fetch)
        if why:
            return why
        dropped |= inherited
    gone = sorted({str(n) for n in range(1, 115)} - present - dropped,
                  key=int)
    if gone:
        return ("سورٌ غائبةٌ كلّياً: " + "، ".join(gone[:5])
                + (f" (و{len(gone) - 5} غيرها)" if len(gone) > 5 else ""))
    # ⭐ والحجبُ برمزٍ آخر لا يُعفيه العدّاد؛ يُعفيه بابان لا ثالث لهما (‏`gate_excused`): صفُّ موافقةٍ لمفتاح المرشّح
    #    (‏`coded_approved` من OWNER_DROP_APPROVALS)، أو صفٌّ «موروث قبل #103» يسمّي السورةَ برمزها لهذا القارئ.
    _rows = load_inherited_declarations() if inherited_rows is None else inherited_rows
    _add = inherited_additions(idx, _rows, coded_approved)
    if _add:
        return (f"المرشّحُ يضيف إلى الصفّ الموروث قبل #103 سوراً أو رموزاً جديدة {_add} بلا صفّ موافقةٍ في "
                f"OWNER_DROP_APPROVALS — الصفُّ الموروث لا يحمي إلا سورَه برموزها")
    excused = gate_excused(idx, coded_approved, _rows)
    unexplained = count - excused
    if unexplained / total > MAX_MISSING_FRAC:
        return (f"غيابٌ غير معلَّل {unexplained}/{total} "
                f"({unexplained / total * 100:.1f}%) > العتبة "
                f"{MAX_MISSING_FRAC * 100:.1f}%"
                + (f" (ومعه {excused} مُسقطةٌ ببترٍ مصدري مسجَّل)" if excused else ""))
    if miss.get("biasedShort"):
        return (f"انحياز الغياب إلى القصر (وسيط {miss.get('medianLen')} مقابل "
                f"{miss.get('medianLenAll')}) — بصمةُ ابتلاعٍ في المحاذاة")
    return None


def object_sha(cl, bucket, key):
    body = cl.get_object(Bucket=bucket, Key=key)["Body"].read()
    return hashlib.sha256(body).hexdigest(), len(body), body


def public_size(key):
    req = urllib.request.Request(f"{PUBLIC}/{key}", method="HEAD",
                                 headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return int(r.headers.get("Content-Length") or -1)
    except Exception as ex:                           # noqa: BLE001
        return f"خطأ: {ex}"


def write_manifest(cl, bucket, prefix, row, tries=5):
    """كتابةٌ شرطية بـ`If-Match`: من سبق فاز، ومن تأخّر أعاد القراءة فرأى صفّه."""
    key = f"{prefix}timings/manifest.json"
    for attempt in range(1, tries + 1):
        etag = None
        try:
            got = cl.get_object(Bucket=bucket, Key=key)
            cur = json.loads(got["Body"].read())
            etag = got.get("ETag")
        except Exception as ex:                       # noqa: BLE001
            # (صيد 2026-10-09) الغيابُ وحدَه مانيفستٌ جديد؛ أيُّ خطأٍ آخر (شبكة · صلاحية ·
            #    JSON تالف) يقف، وإلا كُتب مانيفستٌ فارغ بلا IfMatch فوق الحقيقي.
            if not _is_missing(ex):
                raise SystemExit(f"⛔ تعذّرت قراءة المانيفست ({type(ex).__name__}: "
                                 f"{str(ex)[:80]}) — لا كتابة فوقه")
            cur = {"version": 1, "indexes": []}
        cur["indexes"] = [x for x in cur.get("indexes", [])
                          if not (x.get("riwaya") == row["riwaya"]
                                  and x.get("reciterId") == row["reciterId"])]
        cur["indexes"].append(row)
        cur["updated"] = row["updatedTs"]
        body = json.dumps(cur, ensure_ascii=False).encode("utf-8")
        kw = {"Bucket": bucket, "Key": key, "Body": body,
              "ContentType": "application/json"}
        if etag:
            kw["IfMatch"] = etag
        try:
            cl.put_object(**kw)
            return key, len(body), len(cur["indexes"]), attempt, bool(etag)
        except Exception as ex:                       # noqa: BLE001
            text = str(ex)
            if "PreconditionFailed" in text or "412" in text:
                print(f"  ↻ سبقنا كاتبٌ آخر ({attempt}/{tries}) — أعيد القراءة")
                time.sleep(0.5 * attempt)
                continue
            if "NotImplemented" in text or "IfMatch" in text:
                raise SystemExit(
                    "⛔ الكتابة الشرطية غير مدعومة هنا — لا تُستبدل بقفلٍ أشدّ. "
                    "اجعل المانيفست بكاتبٍ واحد وأبلغ الفريق.")
            raise
    raise SystemExit("⛔ تعذّرت الكتابة الشرطية بعد محاولات — بلاغٌ لا التفاف")


def note_borderline(rep, target, why):
    """يسجّل الحكم **الحدّيّ** مرّةً واحدة لكل (مفتاح، بصمة) في `PROMOTIONS.md`.

    الحدّيّ ليس مرفوضاً ولا مقبولاً: **يبقى في الإنتاج بحُراس HIGH ولا يُرقّى
    ولا يُجمَّد** (‏D-068). وتسجيلُه واجبٌ لأنه بلا سجلٍّ يُقرأ بعد شهرٍ
    «مقبولاً لم يُرقَّ بعد» — والفرق بينهما هو الفرق بين انتظارٍ وقرار.
    """
    ledger = WORK / "borderline.json"
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        seen = json.loads(ledger.read_text(encoding="utf-8"))
    except Exception:                                 # noqa: BLE001
        seen = {}
    if seen.get(target) == rep.get("sha256"):
        return
    rate, lo, hi = severe_ci(rep)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(chr(10) + "**حكمٌ حدّيّ (D-068)** " + time.strftime("%Y-%m-%d %H:%M")
                + " · `" + target + "` · بصمة `" + str(rep.get("sha256"))[:16]
                + "…` — " + why + f" (التقدير {(rate or 0) * 100:.1f}% ·"
                f" المجال [{(lo or 0) * 100:.1f}–{(hi or 0) * 100:.1f}])."
                + " **لا ترقية ولا تجميد**؛ يبقى في الإنتاج بحُراس HIGH."
                + chr(10))
    seen[target] = rep.get("sha256")
    ledger.write_text(json.dumps(seen, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print(f"  📝 سُجِّل حدّياً: {target}")


def log_promotion(rows):
    """الترقية بلا رقمها ادّعاء — فيُسجَّل المصدر والبصمة والحكم ومعدّل العطب."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if not LOG.exists():
        LOG.write_text(
            "# سجل الترقيات — من الاختبار إلى الإنتاج\n\n"
            "> لا سطر هنا بلا حكمٍ مكتوب في `tools/index_qa/state/`، ولا حكمَ\n"
            "> بلا بصمة. والبصمة بصمةُ **البايتات المضغوطة** كما هي على الدلو.\n"
            "> وكل مفتاحٍ هنا **مجمَّد** بعد ترقيته؛ ورفعُ التجميد سطرٌ يُحذف من\n"
            "> `frozen.txt` وسطرٌ يُكتب هنا بسببه.\n\n"
            "| وقت الترقية | المصدر | الهدف | البصمة | الحكم | معدّل العطب | وقت الحكم |\n"
            "|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with LOG.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(f"| {r['when']} | `{r['src']}` | `{r['dst']}` | `{r['sha'][:16]}…` | "
                    f"{r['verdict']} | {r['severe']} | {r['judged']} |\n")


def self_test(cl, bucket, prefix):
    """تجربةٌ كاملة على بادئة `tmp/`: كائنٌ وهمي وثلاثة أحكام — موجبٌ وسالبان.

    **الحارس يُختبر بما يجب أن يردّه** لا بما يجب أن يمرّره وحده.
    ⛔ ولا تُحذف كائنات التجربة بعدها (قاعدة «لا حذف») — تبقى تحت `tmp/` شاهدةً.
    """
    payload = gzip.compress(json.dumps(
        {"schema": 1, "riwaya": "tmp", "reciterId": "selftest",
         "refineVersion": "none", "entries": []}, ensure_ascii=False).encode())
    src = f"{prefix}timings-staging/tmp/selftest.jz"
    cl.put_object(Bucket=bucket, Key=src, Body=payload,
                  ContentType="application/gzip")
    sha = hashlib.sha256(payload).hexdigest()
    rep = {"key": src, "riwaya": "tmp", "reciterId": "selftest",
           "verdict": ACCEPTED, "fatal": [], "band": None,
           "sample": {"seed": 0},
           "severeRate": {"rate": 0.0, "lo": 0.0, "hi": 0.0},
           "sha256": sha, "ts": time.time() + 60,
           "info": {"entries": 0, "refineVersion": "none"}}
    # **الشاهد المسحوب يُختبر بحالتيه**: حكمٌ قبل السحب يُردّ، ومثلُه بعده يمرّ
    # — فالحاجز الذي لا يُرفع تلقائياً يجمّد الأسطول، والذي لا يقع لا يحرس.
    global WITHDRAWN_MAP                                          # noqa: PLW0603
    WITHDRAWN_MAP = dict(withdrawn())
    cut = time.time() + 3600
    WITHDRAWN_MAP["selftest_wd"] = (cut, "تجربةُ سحبٍ")
    wd_old = dict(rep, reciterId="selftest_wd", ts=cut - 60)
    wd_new = dict(rep, reciterId="selftest_wd", ts=cut + 60)
    print(f"— تجربة: رُفع كائنٌ وهمي {src} ({len(payload)} بايت) + حالتان "
          "سالبتان (بصمةٌ مخالفة · عيّنة نطاق) + الشاهدُ المسحوب وبديلُه")
    # (‏الحالة الموجبة تُختبر بأن **سبب الردّ لم يعد السحب** — لا بأنها تُرقّى:
    #  هذا الرِّيب مبنيٌّ بلا مجال ثقة عنقودي فتردّه D-068، وذاك حارسٌ آخر.)
    for name, r, want in (("سحبٌ قديم", wd_old, True), ("بديلٌ بعد السحب", wd_new, False)):
        _t, why = gate(r, {}, prefix, {}, None)
        ok = (why is not None and "مسحوب" in why) is want
        print(f"  {'✅' if ok else '❌'} {name}: {why or 'يمرّ'}")
        if not ok:
            raise SystemExit("⛔ فشل اختبار الشاهد المسحوب — لا ترقية بحارسٍ مكسور")
    # **حكمُ CI وحده لا يُرقّي، والمخالفُ منه يوقف** — قاعدة المشرف تُختبر لا تُوصف.
    ci_rep = dict(rep, source="ci")
    if [x for x in latest_sampled([("ci", ci_rep)])]:
        raise SystemExit("⛔ حكمُ CI صار ممثِّلاً — القاعدة مكسورة")
    _t, why = gate(rep, {}, prefix, {}, None,
                   {rep["sha256"]: dict(rep, source="ci", verdict="مرفوض")})
    print(f"  {'✅' if why and 'تعارض' in why else '❌'} تعارضُ CI: {why}")
    if not (why and "تعارض" in why):
        raise SystemExit("⛔ تعارضُ CI لم يوقف الترقية")
    print("  ✅ حكمُ CI منفرداً لا يصير ممثِّلاً")
    # **الشهادتان من CI (‏D-090) تُختبران بحدودهما**: ملحان مختلفان ومحرّكٌ
    # واحد واتفاقٌ على القبول ⇒ ممثِّل؛ وملحٌ واحد أو محرّكان أو مخالفٌ ⇒ لا شيء.
    eng = "pywhispercpp/ggml-q8 (tiny-ar-quran)"
    c1 = dict(rep, source="ci", engine=eng, sample={"seed": 1, "seedSalt": "ci"}, ts=rep["ts"])
    c2 = dict(rep, source="ci", engine=eng, sample={"seed": 2, "seedSalt": "ci2"}, ts=rep["ts"] + 1)
    pair = ci_pair_reps([("a", c1), ("b", c2)])
    if len(pair) != 2 or any(r.get("source") != CI_PAIR_SOURCE for _n, r in pair):
        raise SystemExit("⛔ شهادتا CI بملحين مختلفين لم تُركَّبا ممثِّلاً")
    if ci_pair_reps([("a", c1), ("b", dict(c2, sample={"seed": 2, "seedSalt": "ci"}))]):
        raise SystemExit("⛔ ملحٌ واحد حُسب شهادتين — القاعدة 3 مكسورة")
    if ci_pair_reps([("a", c1), ("b", dict(c2, engine="other"))]):
        raise SystemExit("⛔ محرّكان مختلفان حُسبا شهادتين — القاعدة 3 مكسورة")
    if ci_pair_reps([("a", c1), ("b", dict(c2, verdict="مرفوض"))]):
        raise SystemExit("⛔ حكمان متعارضان رُكِّبا ممثِّلاً")
    if ci_pair_reps([("a", c1), ("b", dict(c2, sample={"seed": 2}))]):
        raise SystemExit("⛔ ملحٌ غير معلوم حُسب شهادة")

    # **المصدر الثالث `cloud-build` (‏D-095)**: يشغّل `ci_run.py` نفسه على آلات
    # Cloud Build بملح `cb`. يُختبر أمران: أنه **يشهد** كأي مصدر CI، وأنّ
    # **البيئة وحدها لا تزيد الدليل** — فحكمان بملحٍ واحدٍ من بيئتين لا يُزاوجان.
    b1 = dict(rep, source="cloud-build", engine=eng,
              sample={"seed": 3, "seedSalt": "cb"}, ts=rep["ts"] + 2)
    if len(ci_pair_reps([("a", c1), ("b", b1)])) != 2:
        raise SystemExit("⛔ حكمُ Cloud Build لم يُزاوج حكمَ Actions بملحٍ مختلف")
    if ci_pair_reps([("a", c1), ("b", dict(b1, sample={"seed": 3, "seedSalt": "ci"}))]):
        raise SystemExit("⛔ بيئتان بملحٍ واحد حُسبتا شهادتين — البيئةُ ليست ملحاً")
    if ci_pair_reps([("b", b1)]):
        raise SystemExit("⛔ حكمُ Cloud Build وحده رُكِّب ممثِّلاً — ولا ترقية بحكم CI منفرد")

    # **التجميع (‏D-098)** — تعميمُ D-092 من الصفر إلى أيّ عددِ أعطاب.
    # ⛔ **البذرةُ تُشتقّ من الملح كما في `run.py`** (`sha256(riwaya/id/salt)`)
    #    لا تُثبَّت على 1: تثبيتُها كان يُخفي عطبَ D-172 لأنّ كلّ العيّنات
    #    تتصادم فيبدو الجمعُ صحيحاً بالمصادفة. **والاختبارُ يحاكي المنتَج.**
    def _seed_of(salt):
        return int(hashlib.sha256(f"tmp/selftest/{salt}".encode()).hexdigest()[:8], 16)

    def _rp(salt, m, n, verdict=ACCEPTED, engine=eng, src="ci", seed=None):
        return dict(rep, source=src, engine=engine, verdict=verdict,
                    sample={"seed": _seed_of(salt) if seed is None else seed,
                            "seedSalt": salt, "severe": [m, n, [m / n, 0.0, 0.9]]},
                    ts=rep["ts"])
    #  (١) مثالُ twfeeq: 7e‏ 7/200 (3.5%) + cb‏ 8/400 (2.0%) ⇒ 15/600 = 2.5%
    pl = pooled_samples([_rp("local", 7, 200, src="local"), _rp("cb", 8, 400)])
    if pl is None or pl["n"] != 600 or pl["m"] != 15:
        raise SystemExit("⛔ التجميع لم يجمع عيّنتين مستقلّتين")
    if not (0.024 < pl["rate"] < 0.026 and pl["hi"] < SEVERE_CEILING):
        raise SystemExit(f"⛔ حدُّ التجميع خارج المتوقَّع: {pl}")
    #  (٢) ملحٌ واحدٌ من بيئتين لا يُجمَّع — الاستقلالُ بالملح لا بالآلة
    if pooled_samples([_rp("ci", 7, 200), _rp("ci", 8, 400)]) is not None:
        raise SystemExit("⛔ ملحٌ واحد جُمِّع — الاستقلالُ بالملح لا بالمصدر")
    #  (٣) محرّكان لا يُجمَّعان
    if pooled_samples([_rp("ci", 7, 200), _rp("cb", 8, 400, engine="other")]) is not None:
        raise SystemExit("⛔ محرّكان جُمِّعا")
    #  (٤) عيّنةٌ دون الحدّ الأدنى تُبطل التجميع (‏التجميعُ يزيد الدليل ولا يخلقه)
    if pooled_samples([_rp("ci", 0, 10), _rp("cb", 8, 400)]) is not None:
        raise SystemExit("⛔ عيّنةٌ دون الحدّ الأدنى دخلت التجميع")
    #  (٥) مرفوضٌ صريحٌ بتقديرٍ ≥ العتبة يمنع — الخلافُ يُفصل ولا يُذوَّب
    if pooled_samples([_rp("ci", 20, 200, verdict="مرفوض"), _rp("cb", 0, 400)]) is not None:
        raise SystemExit("⛔ رفضٌ صريحٌ ذُوِّب في متوسّطٍ مقبول")
    #  (٦) وقاعدةُ الثلاثة (‏D-092) حالةٌ خاصّةٌ من كلوبر–بيرسون لا قاعدةٌ أخرى
    z = pooled_samples([_rp("ci", 0, 200), _rp("cb", 0, 400)])
    if z is None or not (abs(z["hi"] - 3.0 / 600) < 0.0005):
        raise SystemExit(f"⛔ صفرُ الأعطاب لا يوافق قاعدة الثلاثة: {z}")
    #  (٧) **D-172 — الهويّةُ البذرةُ لا الاسم**: اسمان متّحدان ببذرتين
    #      مختلفتين شاهدان مستقلّان يُعدّان معاً؛ ولو فُهرس بالاسم لطُرح
    #      أحدُهما صامتاً فنقص `n` واتّسع الحدُّ **فانقلب مقبولٌ ممتنعاً**.
    same_name = pooled_samples([_rp("local", 7, 200, src="local", seed=11),
                                _rp("local", 8, 400, src="local", seed=22)])
    if same_name is None or same_name["n"] != 600 or same_name["m"] != 15:
        raise SystemExit(f"⛔ D-172: اسمٌ واحدٌ ببذرتين لم يُعدّ شاهدين: {same_name}")
    #      وبذرةٌ متّحدة إعادةُ قياسٍ يُبقى أحدثُها — **ويُطبع سببُ الطرح**
    dup = pooled_samples([_rp("ci", 7, 200), _rp("cb", 8, 400),
                          dict(_rp("cb", 9, 400), ts=rep["ts"] + 5)])
    if dup is None or dup["n"] != 600 or dup["m"] != 16 or not dup.get("dropped"):
        raise SystemExit(f"⛔ D-172: بذرةٌ متّحدة لم تُعامَل إعادةَ قياسٍ معلَنة: {dup}")
    print("  ✅ D-098: تجميعُ عيّناتٍ بملوحٍ مختلفة بكلوبر–بيرسون؛ والملحُ الواحد "
          "والمحرّكان والعيّنةُ الصغيرة والرفضُ الصريح تمنع؛ وصفرُ الأعطاب = 3/n؛ "
          "وD-172: الاسمُ الواحدُ ببذرتين شاهدان، والبذرةُ المتّحدةُ إعادةُ قياسٍ معلَنة")

    # **D-109** — رفعُ منعِ الرافض الواحد بشروطٍ أربعة.
    #  حالةُ `yousef` الحقيقية: cb 10/400 · ci 5/200 · ci2 **12/200 مرفوض** ·
    #  ورابعٌ cb2 10/400 ⇒ المجموع 37/1200 = 3.08%، وضِعفُه 6.17% > 6.00%.
    four = [_rp("cb", 10, 400), _rp("ci", 5, 200),
            _rp("ci2", 12, 200, verdict="مرفوض (عطبٌ جسيم 6.0% > 5%)"),
            _rp("cb2", 10, 400)]
    d100 = pooled_samples(four)
    if d100 is None or d100.get("rule") != "D-109" or not d100.get("dissent"):
        raise SystemExit(f"⛔ D-109: أربعةُ ملوحٍ برافضٍ واحدٍ دون الضِّعف لم تُجمَّع: {d100}")
    if d100["n"] != 1200 or d100["m"] != 37:
        raise SystemExit(f"⛔ D-109: المجموع خاطئ: {d100}")
    #  (١) ثلاثةُ ملوحٍ فقط ⇒ لا رفعَ للمنع (الشرط: أربعةٌ فأكثر)
    if pooled_samples(four[:3]) is not None:
        raise SystemExit("⛔ D-109: ثلاثةُ ملوحٍ رفعت المنع — الشرطُ أربعة")
    #  (٢) رافضان ⇒ اتفاقٌ لا شذوذ، فيمنعان
    two_bad = list(four)
    two_bad[3] = _rp("cb2", 24, 400, verdict="مرفوض (عطبٌ جسيم 6.0% > 5%)")
    if pooled_samples(two_bad) is not None:
        raise SystemExit("⛔ D-109: رافضان رُفع بهما المنع — الرافضان اتفاقٌ لا شذوذ")
    #  (٣) تقديرُ الرافض ≥ ضِعف المجمَّع ⇒ إشارةُ تكتّلٍ لا ضجيج، فيمنع
    far = list(four)
    far[2] = _rp("ci2", 40, 200, verdict="مرفوض (عطبٌ جسيم 20% > 5%)")
    if pooled_samples(far) is not None:
        raise SystemExit("⛔ D-109: رافضٌ عند ضِعف المجمَّع فأكثر لم يمنع")
    #  (٤) وبلا رافضٍ تبقى القاعدةُ D-098 لا D-109
    clean = [_rp("cb", 10, 400), _rp("ci", 5, 200), _rp("cb2", 10, 400), _rp("ci2", 5, 200)]
    if (pooled_samples(clean) or {}).get("rule") != "D-098":
        raise SystemExit("⛔ D-109: وُسم بلا خلافٍ — القاعدةُ تُسمّى بما وقع")
    print("  ✅ D-109: رافضٌ واحدٌ دون الضِّعف مع أربعة ملوحٍ يُجمَّع ويُذكر شاهدَ "
          "خلاف؛ وثلاثةُ ملوحٍ أو رافضان أو رافضٌ عند الضِّعف تمنع")

    # **D-175** — حكمُ فاحصٍ سابقٍ لإصلاح التبرئة الكاذبة **لا يشهد**.
    #  ⛔ ويُختبر بطرفيه: القديمُ يُردّ، **والجديدُ يمرّ** — فحارسٌ يمنع الصوابَ
    #     أسوأُ من غيابه، ولو مرّ الاختبارُ بالردّ وحده لَما كُشف ذلك.
    op_old = {"kind": "openers", "sha256": rep["sha256"], "scope": "full",
              "commit": "0000000", "swallowed": [], "suspect": []}
    _t, why = gate(dict(rep), {}, prefix, {}, None, None, {rep["sha256"]: op_old})
    if not (why and "أداةٍ سابقة" in why):
        raise SystemExit(f"⛔ D-175: حكمُ فاحصٍ قديمٍ لم يُردّ: {why}")
    op_new = dict(op_old, commit=OPENERS_FIX_COMMIT)
    _t, why = gate(dict(rep), {}, prefix, {}, None, None, {rep["sha256"]: op_new})
    if why and "أداةٍ سابقة" in why:
        raise SystemExit("⛔ D-175: حكمُ الفاحص المصحَّح رُدّ — حارسٌ يمنع الصواب")
    if not openers_tool_ok(op_new) or openers_tool_ok(dict(op_old, commit="")):
        raise SystemExit("⛔ D-175: بصمةُ الأداة لا تُقرأ كما يجب")
    print("  ✅ D-175: حكمُ فاحصٍ قبل إصلاح التبرئة الكاذبة لا يشهد؛ "
          "وحكمُ المصحَّح يمرّ؛ وبلا بصمةِ أداةٍ لا اعتداد")

    # **D-110** — `suspect` مع تأكيدٍ مستقلٍّ = مؤكَّدٌ يمنع؛ ووحدَه بلا أثر.
    #  ⛔ وأوّلُ ما يُختبر أنّ المستخرِج **يعمل أصلاً**: كُتب أوّلَ مرّة بمحرف
    #     تحكّمٍ خفيّ (‏U+0008) في نمطه، فكان **لا يطابق شيئاً أبداً** — قاعدةٌ
    #     تامّةُ المنطق لا تنفُذ ولا تشتكي. **فحارسٌ بلا اختبارٍ ليس حارساً.**
    conf = _swallowed_surahs_from(
        {"fatal": ["بسملة مبتلعة في 67:1 — مؤكَّدة بالصوت"], "sample": {"rows": []}})
    if conf != {67}:
        raise SystemExit(f"⛔ D-110: بلاغُ الابتلاع في fatal لم يُقرأ: {conf}")
    rows = _swallowed_surahs_from(
        {"fatal": [], "sample": {"rows": [{"aid": "37:1", "why": "بسملة مبتلعة"},
                                          {"aid": "9:1", "why": "بدء مبكر"}]}})
    if rows != {37}:
        raise SystemExit(f"⛔ D-110: صفوفُ العيّنة لم تُقرأ أو التُقط غيرُ المبتلع: {rows}")
    if _swallowed_surahs_from({"fatal": ["خلل ما"], "sample": {}}):
        raise SystemExit("⛔ D-110: بلاغٌ غامضٌ بلا رقمِ سورةٍ بُني عليه منع")
    print("  ✅ D-110: بلاغُ الابتلاع يُقرأ من `fatal` ومن صفوف العيّنة برقم "
          "السورة؛ والغامضُ لا يُبنى عليه منع")

    # **D-111 (تنفيذُ قرار المشرف D-171)** — التجميعُ فصلٌ فيسبق إعلانَ التعارض.
    #  حالةُ `nabil` الحقيقية: 7e مقبول 3/200 · ci حدّي 7/200 · ci2 حدّي 9/200.
    loc = dict(rep, source="local", engine=eng, verdict=ACCEPTED,
               sample={"seed": 1, "severe": [3, 200, [0.015, 0.0, 0.04]]}, ts=rep["ts"])
    c_a = _rp("ci", 7, 200, verdict="حدّي (التقدير 3.5% والحدّ الأعلى 7.0% > 5%)")
    c_b = _rp("ci2", 9, 200, verdict="حدّي (التقدير 4.5% والحدّ الأعلى 7.2% > 5%)")
    #  (١) الملحُ الفارغ من مصدرٍ **محلّيّ** يُسمّى `local` فيشهد — وهو أقوى شهادةٍ عندنا
    pl = pooled_samples([loc, c_a, c_b])
    if pl is None or pl["n"] != 600 or pl["m"] != 19 or "local" not in pl["salts"]:
        raise SystemExit(f"⛔ D-111: عيّنةُ 7e المحلية (بلا ملح) لم تدخل التجميع: {pl}")
    if not (pl["hi"] < SEVERE_CEILING):
        raise SystemExit(f"⛔ D-111: المجمَّع 19/600 كان يجب أن يُقبل: {pl}")
    #  (٢) والملحُ الفارغ من مصدرٍ **غيرِ محلّيّ** يبقى مردوداً
    if pooled_samples([dict(c_a, sample={"seed": 1, "severe": [7, 200]}), c_b]) is not None:
        raise SystemExit("⛔ D-111: ملحٌ فارغٌ من مصدرٍ غيرِ محلّيّ دخل التجميع")
    #  (٣) والفصلُ لا يقع مع رافضٍ صريح — الخلافُ الحقيقيُّ يبقى موقوفاً
    if pooled_samples([loc, _rp("ci", 20, 200, verdict="مرفوض (عطبٌ جسيم 10%)"), c_b]) is not None:
        raise SystemExit("⛔ D-111: رافضٌ صريحٌ ذُوِّب في الفصل")
    print("  ✅ D-111/D-171: عيّنةُ 7e المحلية تشهد بملح `local`؛ والمجمَّع 19/600 "
          "يفصل التعارض؛ والفارغُ من غير المحلّيّ والرافضُ الصريح يمنعان")
    if ci_pair_reps([("a", c1), ("b", c2)], human_keys={rep["key"]}):
        raise SystemExit("⛔ مفتاحٌ له حكمُ إنسان رُكِّب له زوجُ CI")
    if len(sampled_candidates([("a", c1), ("b", c2)])) != 2:
        raise SystemExit("⛔ sampled_candidates لا يُخرج زوج CI")
    if len(sampled_candidates([("h", rep), ("a", c1), ("b", c2)])) != 1:
        raise SystemExit("⛔ حكمُ الإنسان لم يغلب زوج CI على المفتاح نفسه")
    print("  ✅ شهادتا CI (‏D-090): ملحان مختلفان + محرّكٌ واحد + اتفاقٌ ⇒ ممثِّل؛ وما دونه لا")
    # **D-092**: زوجٌ كلاهما صفر عطب من 200 ⇒ ممثِّلٌ واحد مجمَّع بحدّ أعلى 3/400؛
    # ومن 30+30 (دون الحدّ الأدنى) لا تجميع؛ وواحدٌ بعطب لا تجميع.
    z1 = dict(c1, sample={"seed": 1, "seedSalt": "ci", "severe": [0, 200, [0.0, 0.0, 0.0]]})
    z2 = dict(c2, sample={"seed": 2, "seedSalt": "ci2", "severe": [0, 200, [0.0, 0.0, 0.0]]})
    pz = ci_pair_reps([("a", z1), ("b", z2)])
    if len(pz) != 1 or not pz[0][1].get("pooled") or abs(pz[0][1]["pooled"]["hi"] - 3 / 400) > 1e-12:
        raise SystemExit("⛔ D-092: زوجٌ صفريّ لم يُجمَّع بحدّ 3/400")
    _t, why = gate(pz[0][1], {}, prefix, {}, None)
    if why and ("عرض صفر" in why or "لا تُغلق" in why):
        raise SystemExit(f"⛔ D-092: الممثِّل المجمَّع رُدّ بحارس العيّنة: {why}")
    s1 = dict(z1, sample=dict(z1["sample"], severe=[0, 30, [0.0, 0.0, 0.0]]))
    s2 = dict(z2, sample=dict(z2["sample"], severe=[0, 30, [0.0, 0.0, 0.0]]))
    if any(r.get("pooled") for _n, r in ci_pair_reps([("a", s1), ("b", s2)])):
        raise SystemExit("⛔ D-092: عيّنتان دون الحدّ الأدنى جُمِّعتا")
    d2 = dict(z2, sample=dict(z2["sample"], severe=[1, 200, [0.005, 0.0, 0.0148]]))
    if any(r.get("pooled") for _n, r in ci_pair_reps([("a", z1), ("b", d2)])):
        raise SystemExit("⛔ D-092: زوجٌ فيه عطب جُمِّع")
    _t, why1 = gate(z1, {}, prefix, {}, None)
    if not (why1 and "عرض صفر" in why1):
        raise SystemExit("⛔ القاعدة 6 لم تعد تردّ الحكم المنفرد الصفري")
    # **D-093**: حدّي CI (تقدير < العتبة، حدّ أعلى ≤ 6%) لا يناقض 7e مقبولاً؛
    # وحدّي بحدّ أعلى 7% أو مرفوض صريح يناقض؛ ولا يسري على زوج CI.
    hb = dict(rep, source="ci", engine=eng, verdict="حدّي (التقدير 3.0% والحدّ الأعلى 5.2% > 5%)",
              sample={"seed": 9, "seedSalt": "ci2", "severe": [6, 199, [0.03, 0.01, 0.052]]})
    human = dict(rep)
    _t, why = gate(human, {}, prefix, {}, None, {rep["sha256"]: hb})
    if why and "تعارض" in why:
        raise SystemExit(f"⛔ D-093: حدّي CI عُدّ تناقضاً: {why}")
    if not human.get("ciBorderline"):
        raise SystemExit("⛔ D-093: لم يُسجَّل الحدّي في الحكم لسطر التجميد")
    hb7 = dict(hb, sample=dict(hb["sample"], severe=[8, 199, [0.04, 0.015, 0.07]]))
    _t, why = gate(dict(rep), {}, prefix, {}, None, {rep["sha256"]: hb7})
    if not (why and "تعارض" in why):
        raise SystemExit("⛔ D-093: حدّي بحدّ أعلى 7% مرّ")
    rj = dict(hb, verdict="مرفوض (عطبٌ جسيم 6.0% > 5%)", sample=dict(hb["sample"], severe=[12, 200, [0.06, 0.03, 0.09]]))
    _t, why = gate(dict(rep), {}, prefix, {}, None, {rep["sha256"]: rj})
    if not (why and "تعارض" in why):
        raise SystemExit("⛔ D-093: مرفوضٌ صريح مرّ")
    pr = dict(rep, source=CI_PAIR_SOURCE)
    _t, why = gate(pr, {}, prefix, {}, None, {rep["sha256"]: hb})
    if not (why and "تعارض" in why):
        raise SystemExit("⛔ D-093: سرى على زوج CI")
    print("  ✅ D-093: حدّي CI (≤6%) لا يناقض 7e مقبولاً؛ و7% أو مرفوضٌ صريح يناقض؛ ولا يسري على زوج CI")
    print("  ✅ D-092: زوجٌ صفريّ ≥59+59 ⇒ ممثِّلٌ مجمَّع بحدّ 3/(n1+n2)؛ ودون الحدّ أو مع عطبٍ لا؛ والقاعدة 6 باقية للمنفرد")
    WITHDRAWN_MAP = None
    return [("self-test", rep),
            ("self-test-bad-sha", dict(rep, sha256="0" * 64)),
            ("self-test-bad-band", dict(rep, band="MED"))]


def main():
    ap = argparse.ArgumentParser(description="ترقية الفهارس المقبولة")
    ap.add_argument("--yes", action="store_true", help="نفّذ (الافتراض عرضٌ فقط)")
    ap.add_argument("--prefix", default="", help="بادئة للتجربة، مثل tmp/")
    ap.add_argument("--self-test", action="store_true",
                    help="اختبار المسار كاملاً على كائنٍ وهمي")
    ap.add_argument("--only", help="مفتاح مصدرٍ بعينه")
    ap.add_argument("--sync-frozen", action="store_true",
                    help="ادفع المرآة المحلية إلى قائمة الدلو (دمجٌ لا استبدال)")
    ap.add_argument("--unfreeze", metavar="KEY", help="رفع تجميدٍ بسببٍ مكتوب")
    ap.add_argument("--allow-shrink", metavar="KEY",
                    help="يأذن بإنقاص مداخل هذا الهدف المنشور بعينه — ومعه --reason إلزاماً")
    ap.add_argument("--reason", help="سبب رفع التجميد — إلزامي معه")
    ap.add_argument("--allow-truncated", metavar="سبب",
                    help="ترقيةُ فهرسٍ فيه سورةٌ مبتورةُ المصدر — يجب أن يذكر "
                         "السببُ أرقامَ السور، ويُسجَّل في السجل")
    ap.add_argument("--override", metavar="سبب",
                    help="ترقيةٌ بتجاوزٍ صريح رغم أن الحكم ليس «مقبول» — "
                         "يُكتب السبب في السجل، ولا يُعدَّل وسمُ الحكم")
    a = ap.parse_args()

    # ⛔⛔ **`--prefix` بادئةُ كتابةٍ لا مِصفاة** (وقع 2026-09-11): ظُنّ أنه
    #    يحصر الحكمَ في رواية، فكُتب `--prefix timings-staging/douri/` فنُشرت
    #    أربعون فهرساً في **شجرةٍ ظِلٍّ** `timings-staging/douri/timings/…`
    #    ببيانٍ زائفٍ فيها. الشجرةُ الحقيقية سلِمت، لكنّ الكائناتِ بقيت
    #    (‏ولا حذفَ على الدلو). ⇒ لا تُقبل إلا بادئةُ تجربةٍ صريحة.
    if a.prefix and not a.prefix.startswith(("tmp/", "test/", "sandbox/")):
        raise SystemExit(
            f"⛔ `--prefix {a.prefix}` بادئةُ **كتابة** لا مِصفاة — وهي تُنشئ "
            "شجرةً ظِلّاً. للحصر استعمل `--only <المفتاح>`؛ وللتجربة "
            "`--prefix tmp/`.")

    if a.unfreeze:
        unfreeze(a.unfreeze, a.reason)
        return

    cl, bucket = s3()
    frozen, frozen_text, _etag = load_frozen(cl, bucket)
    holds = held()
    drop_approvals = load_drop_approvals()
    if a.sync_frozen:
        local = FROZEN.read_text(encoding="utf-8") if FROZEN.exists() else ""
        merged = dict(frozen)
        body = frozen_text.rstrip(chr(10))
        added = 0
        for raw in local.splitlines():
            row = raw.split("#")[0].strip().split()
            if len(row) >= 2 and merged.get(row[0]) != row[1]:
                body = (body + chr(10) if body else "") + raw
                merged[row[0]] = row[1]
                added += 1
        size = put_frozen(cl, bucket, body + chr(10), _etag)
        print(f"↑ {FROZEN_KEY} ({size} بايت · {len(merged)} مفتاحاً · أُضيف {added}) "
              f"· تحقّق عام {public_size(FROZEN_KEY)}")
        return
    everywhere = (self_test(cl, bucket, a.prefix) if a.self_test
                  else (list(REPORTS_CACHE) if REPORTS_CACHE is not None
                        else list(reports()) + bucket_reports(cl, bucket)))
    if a.yes and READ_FAILED:
        raise SystemExit(f"⛔ تعذّرت قراءة {READ_FAILED} حكماً من الدلو — قد يكون بينها رفضٌ؛ لا ترقية")
    ci_reports = ci_map(everywhere)
    openers_reports = None if a.self_test else openers_map(everywhere)
    # ⛔ **D-111 كانت نصفَ مطبَّقة**: بُنيت في الراصد وغابت هنا — والراصدُ
    #    يفحص ثمّ **يستدعي `main` هي التي تُرقّي**، فكان يقول «يمرّ» ثمّ يردُّه
    #    هذا المسار بالتعارض نفسِه، **فبقي `nabil` محبوساً دورتين بعد إصلاحه**.
    #    وهي عينُ قاعدة `sampling_skip_reason`: **قاعدةٌ في أداةٍ وغائبةٌ عن
    #    أختها ليست قاعدة — هي عادةُ أداة.** ⇒ الفاصلُ حيث يقع الحكم.
    pooled_map = None if a.self_test else pooled_map_of(everywhere)
    items = everywhere if a.self_test else sampled_candidates(everywhere)
    if a.only:
        items = [(n, r) for n, r in items if r.get("key") == a.only]

    ready, refused, done = [], [], []
    verified_promotions = []
    for name, rep in items:
        target, why = gate(rep, frozen, a.prefix, holds, a.override,
                           ci_reports, openers_reports, pooled_map, drop_approvals)
        if why:
            refused.append((rep.get("key"), why))
            if why.startswith("حدّيّ") and a.yes:
                note_borderline(rep, target, why)
            continue
        ready.append((name, rep, target))

    print(f"أحكامٌ مقروءة: {len(items)} · مرشّحون: {len(ready)} · مرفوضون: {len(refused)}")
    # ⛔ **حدُّ الطباعة يصنع عمىً**: كانت تُطبع أربعون سبباً من مئاتٍ فيسقط
    #    سببُ المرشّحين الحقيقيين — من `timings-staging/` — تحت ركامِ أسبابِ
    #    فهارسِ الإنتاج المعادِ حكمُها، **فبقي ثلاثةٌ محبوسون ساعاتٍ بلا سببٍ
    #    ظاهر وأنا أقرأ «صفر مرشّحين» ولا أرى لماذا**. ⇒ المرشّحون أوّلاً،
    #    وبلا سقف؛ وما عداهم بسقفه.
    stage = [(k, w) for k, w in refused if str(k).startswith("timings-staging/")]
    other = [(k, w) for k, w in refused if not str(k).startswith("timings-staging/")]
    for key, why in stage:
        print(f"  ⛔ {key}: {why}")
    for key, why in other[:20]:
        print(f"  ⛔ {key}: {why}")
    if len(other) > 20:
        print(f"  … و{len(other) - 20} سبباً آخر لفهارسِ إنتاجٍ أُعيد حكمُها")

    # ⛔⛔ **الصمتُ الثالث** (‏قِيس 2026-09-10): مرشَّحٌ في المسرح **له أحكامٌ
    #    صوتيّةٌ كاملة** وتُبطلها قاعدةٌ من قواعد التجميع (‏ملحٌ مجهول · محرّكان ·
    #    رافضان) **لا يخرج له ممثِّلٌ أصلاً**، فلا يُطبع مرشَّحاً ولا مرفوضاً —
    #    **يختفي**. ومكث `alosfor.4a60a12a` بأحد عشر ملحاً و`qasm.c2daaf98`
    #    بأربعة **أربعةَ أيّامٍ في هذا الصمت**، ولا سطرَ واحدٌ يدلّ عليهما.
    #    ⇒ **هذا إعلانٌ لا حكم**: لا يُرقّي ولا يُغيّر بوّابةً، إنما يمنع أن
    #    يبتلع الصمتُ مرشَّحاً. (‏وهي عينُ قاعدة «المرشّحون أوّلاً وبلا سقف»
    #    أعلاه: **ما لا يُطبع لا يُعالَج**.)
    judged = {r.get("key") for _n, r in items}
    mute = {}
    for _n, rep in everywhere:
        k = rep.get("key") or ""
        if (str(k).startswith("timings-staging/") and k not in judged
                and has_audio_sample(rep)):
            mute.setdefault(k, set()).add(
                ((rep.get("sample") or {}).get("seedSalt") or "—"))
    # ⛔ **والحدُّ أربعةُ ملوحٍ فأكثر ولقارئٍ غيرِ منشور**: ما دون ذلك صمتٌ
    #    متوقَّعٌ (‏ملحٌ واحدٌ لا يُجمَّع أصلاً)، وإغراقُ اللوحة به يُعيد العمى
    #    الذي جاء هذا السطرُ يرفعه. **والمقصودُ: حوسبةُ بوّابةٍ أُنفقت بلا حكم.**
    live_ids = {str(t).rsplit("/", 1)[-1][:-3] for t in (frozen or {})}
    for key in sorted(mute):
        if len(mute[key]) < 4:
            continue
        rid = str(key).rsplit("/", 1)[-1].split(".")[0]
        if rid in live_ids:
            continue
        salts = "+".join(sorted(mute[key]))
        print(f"  🔇 {key}: أحكامٌ صوتيّةٌ موجودة ({len(mute[key])}: {salts}) "
              f"**ولا ممثِّلَ للتجميع** — يُفحص بـ`pooled_samples` (‏ملحٌ مجهول "
              f"أو محرّكان أو رافضان)، ولا يُعَدّ مرفوضاً بهذا السطر")

    promoted_targets = set()
    for _name, rep, target in ready:
        src = rep["key"]
        if target in promoted_targets:
            continue          # الهدف رُقّي في هذه الجولة (زوجُ CI يعطي مرشّحين — D-090)
        try:
            live_sha, size, body = object_sha(cl, bucket, src)
        except Exception as ex:                       # noqa: BLE001
            print(f"  ⛔ {src}: تعذّر قراءة الكائن — {ex}")
            continue
        if live_sha != rep["sha256"]:
            print(f"  🔴 {src}: الفهرس تغيّر بعد الحكم "
                  f"({live_sha[:12]}… ≠ {rep['sha256'][:12]}…) — أعِد التدقيق، ولا يُصلَح")
            continue
        head = cl.head_object(Bucket=bucket, Key=src)
        if head["LastModified"].timestamp() > float(rep.get("ts") or 0):
            print(f"  🔴 {src}: الكائن أحدث من حكمه — رفعٌ مكرّر، وقوفٌ لا ترقية")
            continue
        stem = Path(src).name[:-3]                    # فحصٌ ثالث مجاني: لاحقة الاسم
        if "." in stem:
            tag = stem.rsplit(".", 1)[-1]
            if len(tag) == 8 and not live_sha.startswith(tag):
                print(f"  ⚠️ {src}: لاحقة الاسم {tag} لا تطابق البصمة {live_sha[:8]} "
                      "(الاسم يُكتب والبصمة تُحسب — البصمة هي الحكم)")
        if target in frozen and frozen[target] != live_sha:
            print(f"  🔴 {target}: مجمَّد ببصمةٍ أخرى — حادثةٌ تُبلَّغ ولا تُكتب")
            continue
        # **بترُ المصدر يُفحص قبل النسخ** — من تشخيص الكتالوج لا من الفهرس،
        # فالفهرس لا يعرف أن صوته ناقص.
        # **التشخيص يوصف به الصوت لا بايتات الفهرس.** فبصمتُه تُقابل بالفهرس
        # **المنشور** لذلك القارئ لا بالمرشّح: تابعُ github-12 لا يكتب تشخيصاً
        # إلا بعد نشر، فمقابلتُه بمفتاح الاختبار تجعل كل مرشّحٍ «قديم التشخيص»
        # أبداً — قفلٌ يمنع كل ترقية بحجّة انتظارٍ لا ينتهي.
        published = f"timings/{rep['riwaya']}/{rep['reciterId']}.jz"
        try:
            pub_etag = cl.head_object(Bucket=bucket, Key=published).get("ETag")
        except Exception:                             # noqa: BLE001
            pub_etag = None
        cut, diag_state = truncation(cl, bucket, rep["riwaya"], rep["reciterId"],
                                     pub_etag)
        # وسورةٌ أُسقطت من المرشّح لا تُحسب عليه: التشخيص يصف الفهرس المنشور
        # وفيه السورة، والمرشّح خالٍ منها — وهذا هو الإصلاح لا العيب.
        idx_peek = json.loads(gzip.decompress(body).decode("utf-8"))
        gone = {e["ayahId"].split(":")[0] for e in idx_peek.get("entries", [])}
        cut = [r for r in cut if str(r.get("surah")) in gone]
        # المرشّح قد يكون أصلح **الصوت المشار إليه نفسه** ببديلٍ مسجّل محصور
        # في السورة. لا يكفي نجاح QA ولا اكتمال العدد وحدهما: يجب أن يطابق كل
        # ayahId رابطَ البديل exact للقارئ/الرواية/السورة، وإلا يبقى المنع.
        unresolved_cut = []
        for cut_row in cut:
            fixed, evidence = registered_source_remediation(
                idx_peek, rep["riwaya"], rep["reciterId"], cut_row.get("surah"))
            # ⭐ أو بادئةٌ معلَنةُ الذيل (أمر المالك 2026-10-02) — لا توقيتٌ على صوتٍ ناقص.
            tail_ok = False
            if not fixed:
                tail_ok, tail_ev = declared_truncated_tail(idx_peek, cut_row.get("surah"))
                if tail_ok:
                    fixed, evidence = True, tail_ev
                else:
                    # ⭐ الباب الثالث (أمر المالك 2026-10-31): آياتٌ غائبةٌ في الوسط معلَنةٌ بدليل.
                    gap_ok, gap_ev = declared_truncated_gaps(idx_peek, cut_row.get("surah"))
                    if gap_ok:
                        tail_ok, fixed, evidence = True, True, gap_ev
                    else:
                        evidence += f" · ولا بادئةَ معلَنةَ الذيل: {tail_ev} · ولا حجبَ وسطيّاً معلَناً: {gap_ev}"
            if fixed:
                print(f"  ✅ {src}: عولج بترُ س{cut_row.get('surah')} "
                      + ("ببادئةٍ أو حجبٍ وسطيٍّ معلَن" if tail_ok else "ببديلٍ مسجّل كامل")
                      + f" — {evidence}")
            else:
                unresolved_cut.append(cut_row)
                print(f"     ↳ س{cut_row.get('surah')}: البديل لا يعفي من "
                      f"حارس البتر — {evidence}")
        cut = unresolved_cut
        if cut:
            names = "، ".join(str(r.get("surah")) for r in cut[:5])
            # **إن كان لها علاجٌ مسجَّل فقُله** — لئلا يُعاد عملٌ تمّ. ووسمُ
            # github-12 يميّز بحقٍّ: الإسقاط أزال **إشارة الفهرس** إلى العيب
            # ولم يُزل العيب (`audioStillDefective`)، فالصوت باقٍ معيباً وأيّ
            # بناءٍ جديد عليه يلتقطه من جديد.
            ready = [r.get("remediation", {}).get("stagingKey") for r in cut
                     if isinstance(r.get("remediation"), dict)]
            ready = [x for x in ready if x]
            if ready:
                print("     ↳ نسخةٌ معالَجةٌ بالإسقاط موجودة: " + "، ".join(ready)
                      + " — والصوت نفسه ما زال معيباً")
            # **استثناءُ البتر يُسمّي سورَه ولا يُمنح جملةً.** وهو منفصلٌ عن
            # `--override`: ذاك رأيٌ في **عتبة الحكم**، وهذا قبولٌ بأن يُشحن
            # توقيتٌ على **صوتٍ ناقص** — والخلط بينهما يجعل تجاوزاً واحداً
            # يفتح بابين. ولذلك يُشترط أن يذكر السببُ كل سورةٍ بعينها.
            wanted = {str(r.get("surah")) for r in cut}
            given = set(re.findall(r"\d+", a.allow_truncated or ""))
            if not (a.allow_truncated and wanted <= given):
                print(f"  🔴 {src}: سورٌ مبتورةٌ في المصدر ({names}) — "
                      "لا ترقية إلا باستثناءٍ يسمّيها في --allow-truncated")
                continue
            detail = "، ".join(
                f"{r.get('surah')} (نسبة المدة {r.get('durationRatio')})"
                for r in cut)
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as f:
                f.write(chr(10) + "**استثناءُ بترٍ مصدريّ** "
                        + time.strftime("%Y-%m-%d %H:%M") + " · `" + target
                        + "`" + chr(10) + "- **السور المبتورة:** " + detail
                        + chr(10) + "- **السبب:** " + a.allow_truncated + chr(10)
                        + "- ⚠️ التوقيت في هذه السور يقع على **صوتٍ ناقص**؛"
                        " والمستهلك يراها كسائر السور ما لم يُستثنَ عنده."
                        + chr(10))
            print(f"  ⚠️ {src}: قُبل بترُ ({names}) باستثناءٍ مسجَّل")
        if diag_state == "stale":
            # **يُحجَز ولا يُسقَط:** التابع يعيد كتابة التشخيص عند كل نشر،
            # فبصمةٌ مخالفة تعني «التشخيص في الطريق» لا «مفقود» — والقيد يُرفع
            # من تلقائه عند أول تطابق (github-12).
            print(f"  ⏳ {src}: تشخيص الكتالوج يصف فهرساً آخر (بصمةٌ مخالفة) — "
                  "يُنتظر ولا يُرقّى")
            continue
        if diag_state == "missing":
            print(f"  ⚠️ {src}: لا تشخيص كتالوج لهذا القارئ — "
                  "البترُ المصدري غير مفحوص (يُرقّى بحكمه الصوتي وحده)")
        idx = json.loads(gzip.decompress(body).decode("utf-8"))
        # ⛔ **حارسُ خلط المحرّكات** (‏كتبته جلسةٌ أخرى 2026-09-07): أنتجت
        #    الدورةُ الآليةُ `op=source_timing_splice:37` — دسّت سورةً من مصدر
        #    التوقيت في فهرسٍ من محرّكنا، والترويسةُ تقول `align-0.2` وحده
        #    **فتكذب على قارئها**. والقاعدة: **فهرسٌ واحد = محرّكٌ واحد وجيلٌ
        #    واحد**، ومن قبِل المختلط لا يعرف أيَّ حكمٍ يُنزل على أيّ موضع.
        #
        # ⛔⛔ **ونُقل إلى هنا 2026-09-07 (‏جنديّ الفهرسة): حكمُه كما هو ولم
        #    يُمسّ، وإنما موضعُه كان فوق سطر `idx = …` فيقرأ متغيّراً لم
        #    يُسنَد** — فانهار `promote.py` كلُّه بـ`UnboundLocalError` على
        #    **أوّل مرشّحٍ أيّاً كان** (‏مقيسٌ 23:2xZ)، أي أنّ البوابةَ توقّفت عن
        #    ترقية كلِّ أحد لا عن ردّ المخالف وحده. وهو **العطبُ نفسُه حرفاً**
        #    الذي وقع في حارس D-186 أمسِ ووُثّق في المرجع الجامع (‏الدرس
        #    الخامس عشر) — تكرّر لأنّ الدرسَ كان في مستندٍ لا في مكانِ الخطأ.
        #    ⇒ فليبقَ هذان الحارسان متجاورَين تحت سطر التحميل: **كلُّ حارسٍ
        #    يقرأ `idx` موضعُه بعده، بلا استثناء.**
        _tr0 = idx.get("transform")
        _tr0 = _tr0 if isinstance(_tr0, dict) else {"op": _tr0 or ""}
        if _op_mixes_engines(_tr0.get("op") or ""):
            print(f"  ⛔ {src}: تحويلٌ يخلط محرّكين في فهرسٍ واحد — "
                  "فهرسٌ واحد = محرّكٌ واحد وجيلٌ واحد")
            continue
        # ⛔ **حارسُ قاعدة D-186 في الأداة لا في الوصيّة** (‏2026-09-06):
        #    أنتجت الدورةُ الآليةُ بصمةً بـ`drop_surah:56,110` — وسورةُ 56
        #    (الواقعة) 96 آية، وتعديلُ D-186 ينصّ: «لا إسقاط لسورةٍ
        #    تزيد على 20 آية إلا بإذنٍ نصّيّ». فالقاعدةُ كانت في قرارٍ
        #    **ولا حارسَ يمنعها**، فخالفَتها أداةٌ تعمل بلا إنسان.
        #    **الوصيّةُ لا تحرس؛ الحارسُ يحرس.**
        # ⛔⛔ وموضعُه **بعد تحميل `idx`** لا قبله (‏عطبٌ مقيس 2026-09-06 22:4xZ):
        #    كُتب أوّلَ مرّةٍ فوق سطر التحميل، فكان يقرأ `idx` غيرَ المسنَد —
        #    فينهار `UnboundLocalError` على أوّل مرشّح، **أو أسوأُ منه**: يقرأ
        #    `idx` **المرشَّحِ السابق** في الدورات التالية فيحكم على فهرسٍ
        #    بتحويلِ غيره. وهو عمىً في اتجاهين: يمنع البريء ويُمرّر المخالف.
        _cg = census_gate(cl, bucket, src, live_sha, idx)
        if _cg:
            print(f"  ⛔ {src}: {_cg}")
            continue
        # ⛔ **بوّابةُ السماع** (‏fixT · 2026-10-03 · تدقيقُ الجولة الثانية البند 3): كبسُ الذيل
        #    عبر 5155 سورةً مرّ من كلّ حارسٍ أعلاه (‏husary_warsh 0/800 وفيه 41 آيةً منحرفة).
        #    فكلُّ مرشّحٍ يخالف المنشورَ في سورةٍ يلزمه حكمُ سماعٍ على بصمته بعينها، يُعاد حسابُه
        #    هنا من الخرائط ومداخل المرشّح (‏`heard_gate.gate_error`) ولا يُقرأ حكمٌ مكتوب.
        _hg = heard_gate_check(cl, bucket, src, live_sha, idx, published)
        if _hg:
            print(f"  ⛔ {src}: {_hg}")
            continue
        _op = _tr0.get("op") or ""
        if _op.startswith("drop_surah:") and not a.allow_truncated:
            _big = [n for n in (int(x) for x in re.findall(r"\d+", _op))
                    if 1 <= n <= 114 and _AYAH_COUNTS[n - 1] > 20]
            if _big:
                _nm = "، ".join(f"س{n} ({_AYAH_COUNTS[n - 1]} آية)" for n in _big)
                print(f"  ⛔ {src}: إسقاطُ {_nm} يخالف تعديلَ D-186 — "
                      "لا إسقاط لما زاد على 20 آية إلا بإذنٍ نصّيّ")
                continue
        # شرطا الفهرس نفسه (لا الحكم): أثرُ الصقل ووسمُ الاكتمال.
        drop_parent, drop_parent_sha = None, None
        if (isinstance(idx.get("transform"), dict)
                and idx["transform"].get("dropSurah")
                and not str(idx["transform"].get("op") or "").startswith("drop_surah")):
            # الأصل من الإنتاج وحده، لا من مفتاح حر يختاره صانع المرشح.
            try:
                drop_parent_sha, _, drop_body = object_sha(cl, bucket, published)
                drop_parent = json.loads(gzip.decompress(drop_body))
            except Exception as ex:
                print(f"  ⛔ {src}: تعذر إثبات أصل إعلان الغياب: {ex}")
                continue
        # موافقةُ المالك على الحجب المؤقّت الموروث: صفُّه لمفتاح المرشّح ∩ ما يسمّيه --allow-truncated.
        _own = (frozenset(load_drop_approvals().get(src, frozenset()))
                & frozenset(int(x) for x in re.findall(r"\d+", a.allow_truncated or "")))
        def _chain_fetch(key):
            return cl.get_object(Bucket=bucket, Key=key)["Body"].read()
        bad = (index_gate(idx, parent=drop_parent, parent_sha=drop_parent_sha, owner_approved=_own,
                          coded_approved=load_drop_approvals().get(src, frozenset()), chain_fetch=_chain_fetch)
               or catalog_gate(idx, catalog(cl, bucket)))
        if not bad:
            try:
                _live = json.loads(gzip.decompress(object_sha(cl, bucket, published)[2]))
            except Exception as ex:                   # noqa: BLE001
                if not _is_missing(ex):
                    print(f"  ⛔ {src}: تعذّرت قراءة المنشور لفحص رموز الحجب: {ex}")
                    continue
                _live = None
            bad = coded_drop_gate(idx, _live, load_drop_approvals().get(src, frozenset()))
        if bad:
            print(f"  ⛔ {src}: {bad}")
            continue
        # ⛔⛔ **لا ترقيةَ تُنقص المنشور** (عطبٌ مقيسٌ 2026-09-25 03:00Z): رقّى
        #    النبّاضُ `soufi_sousi.75528eb3` (6216 مدخلاً) فوق منشورٍ بـ6234 لأنّ
        #    الهدفَ تُرك مفتوحاً وحكمَه مقبول — فغابت 18 آيةً عن المستخدم. وشرطُ
        #    الزيادة كان في `restore_loop` وحده والنبّاضُ لا يمرّ به. ⇒ الحارسُ هنا
        #    حيث يمرّ كلُّ كاتب. ولا يُتجاوز إلا بـ`--allow-shrink` يسمّي الهدفَ
        #    نفسَه مع `--reason` (كإسقاطٍ مقصودٍ لسورةٍ تالفة).
        _shrink = shrink_refusal(cl, bucket, target, len(idx.get("entries", [])),
                                 a.allow_shrink, a.reason,
                                 new_ids=[e.get("ayahId") for e in idx.get("entries", [])],
                                 key=src, idx=idx)
        if _shrink:
            print(f"  ⛔ {src}: {_shrink}")
            continue
        row = {"riwaya": rep["riwaya"], "reciterId": rep["reciterId"],
               "entries": len(idx.get("entries", [])),
               "refineVersion": idx.get("refineVersion"),
               "sha256": live_sha, "updatedTs": int(time.time() * 1000)}
        # `severeRate` يأتي رقماً في بعض التقارير وقاموساً بمجاله في غيرها —
        # فيُقرأ الشكلان، ولا يُفترض شكلٌ واحد (وقع الافتراض فأسقط أول ترقية).
        severe = rep.get("severeRate")
        if rep.get("pooled"):
            pz = rep["pooled"]
            # ⛔ **السطرُ يصف ما وقع لا ما توقّعناه.** كان النصُّ ثابتاً «صفر عطب
            #    — D-092» فطُبع على ترقياتٍ مجمَّعةٍ **فيها أعطاب** (‏D-098):
            #    `m_harfoush` جُمّد بـ«صفر عطب» وأجزاؤه `[5,200]+[5,200]`.
            #    وسطرُ التجميد **سجلٌّ دائم**، فكذبُه يبقى بعد أن يُنسى سببُه.
            #    ⇒ القاعدةُ والملوحُ والأعطابُ تُقرأ من الحساب نفسه.
            salts = pz.get("salts")
            m = pz.get("m")
            # ⛔ **وشاهدُ الخلاف يُذكر** (‏D-109): ترقيةٌ فيها رافضٌ منفرد
            #    **ليست إجماعاً**، والسكوتُ عنه في سطرٍ دائمٍ يجعلها تُقرأ كذلك.
            ds = pz.get("dissent") or []
            rate = (f"حدّ أعلى {pz['hi'] * 100:.2f}% من {pz['n']} حدّ "
                    + (f"بملوح {'+'.join(salts)} " if salts else "بملحين ")
                    + f"({'+'.join(str(x) for x in pz['parts'])}، "
                    + (f"{m} عطباً" if m else "صفر عطب")
                    + f" — {pz.get('rule', 'D-092')})"
                    + ("".join(f" ⚠️ خلافٌ مذكور: ملح {d['salt']} رفض بـ"
                               f"{d['rate'] * 100:.1f}% من {d['n']}" for d in ds)))
        elif isinstance(severe, dict):
            rate = (f"{severe.get('rate', 0) * 100:.1f}% "
                    f"[{severe.get('lo', 0) * 100:.1f}–{severe.get('hi', 0) * 100:.1f}]")
        elif isinstance(severe, (int, float)):
            rate = f"{severe * 100:.1f}%"
        else:
            rate = "—"
        if not a.yes:
            print(f"  ✅ جاهز: {src} → {target} · مداخل {row['entries']} · "
                  f"عطب {rate} · بصمة {live_sha[:12]}… (عرضٌ فقط، أضف --yes)")
            continue
        # الفهرس قد يكون دُقِّق **في مكانه** (مفتاحه هو مفتاح الإنتاج) — فلا
        # نسخ حينئذٍ، ويبقى للترقية معناها: المانيفست والتجميد والسجل.
        if src != target:
            cl.copy_object(Bucket=bucket, Key=target,
                           CopySource={"Bucket": bucket, "Key": src},
                           ContentType="application/gzip",
                           MetadataDirective="REPLACE")
        else:
            print(f"  ↔ {src}: دُقِّق في مكانه — لا نسخ، والترقية تسجيلٌ وتجميد")
        got = cl.head_object(Bucket=bucket, Key=target)["ContentLength"]
        pub = public_size(target)
        ok = got == size and pub == size
        print(f"  ↑ {target} · الدلو {got} · العام {pub} · المصدر {size} "
              f"→ {'✅' if ok else '❌'}")
        if not ok:
            print("  ⛔ لم يتحقّق الحجم — لا يُكتب المانيفست ولا يُجمَّد")
            continue
        mkey, mlen, count, tries, cond = write_manifest(cl, bucket, a.prefix, row)
        mpub = public_size(mkey)
        print(f"  ↑ {mkey} ({mlen} بايت · {count} فهرساً · محاولات {tries} · "
              f"شرطية {'نعم' if cond else 'أول كتابة'}) · العام {mpub} "
              f"→ {'✅' if mpub == mlen else '❌'}")
        if mpub != mlen:
            # (صيد 2026-10-09) المانيفست العام لا يطابق ما كُتب (‏تأخّرُ الحافة أو كتابةٌ متزامنة):
            #    يُعلَن صراحةً فلا يقرأ restore_loop الخرجَ نجاحاً (‏يشترط غيابَ «→ ❌»)،
            #    ⛔ لكنّ التجميد يمضي: الفهرسُ منشورٌ في الهدف أصلاً، وتركُه بلا تجميد
            #    يفتحه لـkeepalive فيرقّي فوقه نسخةً أقدم (سابقة fateh_douri).
            print("  ⛔ المانيفست العام لا يطابق المكتوب — يُجمَّد المنشور ولا يُعدّ نجاحاً تامّاً")
        if a.override:
            note = "ترقية بتجاوزٍ صريح"
        elif approved_drop(rep, drop_approvals):
            note = ("ترقية بإسقاطٍ معتمد (سور " + str(rep.get("declaredDrops"))
                    + " · rule_ref: " + "؛ ".join(drop_approval_refs(rep.get("key"))) + ")")
        else:
            note = "ترقية بحكمٍ"
        if rep.get("ciBorderline"):
            cb = rep["ciBorderline"]
            note += (f" (‏7e مقبول؛ وCI/{cb.get('salt')} حدّي {cb['rate'] * 100:.1f}% "
                     f"بحدّ أعلى {cb['hi'] * 100:.1f}% — D-093)")
        line = freeze(cl, bucket, target, live_sha,
                      f"{note} · عطب {rate} · مداخل {row['entries']}")
        print(f"  🧊 جُمّد: {line}")
        if a.override:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as f:
                f.write(chr(10) + "**ترقيةٌ بتجاوزٍ صريح** "
                        + time.strftime("%Y-%m-%d %H:%M") + " · `" + target
                        + "` · بصمة `" + live_sha[:16] + "…`" + chr(10)
                        + "- **حكم الفهرس كما هو ولم يُعدَّل:** "
                        + str(rep.get("verdict")) + chr(10)
                        + "- **السبب:** " + a.override + chr(10))
        if mpub == mlen:
            verified_promotions.append({"src": src, "dst": target, "sha256": live_sha})
        promoted_targets.add(target)
        done.append({"when": time.strftime("%Y-%m-%d %H:%M")
                     + (" (تجربة)" if a.self_test else ""),
                     "src": src, "dst": target, "sha": live_sha,
                     "verdict": rep["verdict"], "severe": rate,
                     "judged": time.strftime("%Y-%m-%d %H:%M",
                                             time.localtime(rep.get("ts") or 0))})
    if done:
        log_promotion(done)
        print(f"سُجّلت {len(done)} ترقية في {LOG.relative_to(ROOT)}")
    elif a.yes:
        print("لا ترقية — ولا شيء كُتب.")
    print("PROMOTION_RESULT_V1=" + json.dumps({"verified": verified_promotions}, ensure_ascii=False))


if __name__ == "__main__":
    main()
