# -*- coding: utf-8 -*-
"""شاهدُ Whisper medium لنوافذ الإحصاء التي «تعذّر تفريغها» (‏فراغُ fwd/dec/long) — 2026-12-13.

⭐ **سببُه مقيس (‏akri_qalun.6c348488):** بوّابةُ الإحصاء تردّ المرشّحَ بـ«9 نوافذ تعذّر تفريغها» مع صفرِ
آيةٍ تعذّر سماعُها؛ فتفريغُ Tiny فارغٌ على قصاصاتٍ قصيرة (‏89:30 · 91:15 · 93:11 · 97:5 · 104:9 ·
105:5 · 113:5) في ملفّاتها الصحيحة، وبلا شاهدٍ ثانٍ لا يُعرف أصمتٌ هو أم عطبُ أداة.

## ما يُثبته (‏من PCM الأصليّ ببصمته · نافذةُ الآية من المرشّح نفسِه ± `PAD_MS`)
تفريغُ Whisper medium (‏float32 · beam 5 · faster-whisper مثبَّت) يجب أن:
  - يكونَ غيرَ فارغ، بكلماتٍ بأزمنةٍ مطلقةٍ داخل النافذة، ومتوسطُ احتمالها ≥ `MIN_PROB`؛
  - يطابقَ **نصَّ الآية المتوقَّعَ** بحروفه المطبَّعة بنسبة ≥ `MIN_RATIO` (‏صارمة) ولا يزيدَ عليه
    ولا ينقصَ عنه خارج `LEN_LO`–`LEN_HI` من طوله؛
  - **ويتفوّقَ على كلّ آيةٍ أخرى من السورة بهامش `RIVAL_MARGIN`**، فلا يُقبل تفريغٌ يشبه آيةً أخرى
    (‏وآيةٌ مطابقةُ النصّ لغيرها تُردّ لأنّ الموضعَ لا يُحسم بالنصّ)؛
  - يغطّيَ ≥ `SPAN_MIN` من مدّة مدخل الآية في المرشّح.
⇒ الفراغُ والكاذبُ والآيةُ الأخرى والمقطوعُ والمزيدُ كلُّها تُردّ.

## ما لا يفعله (‏حدودٌ لا تُكسر)
- لا يغيّر حكمَ أيّ صفّ (‏بريء/غير حاسم/طفيف/جسيم/تعذّر) ولا يمسّ حارسَ «>50% غير حاسم» ولا عتبةَ 5%؛
  ولا يُسقط إلا **عدَّ النوافذ الفارغة** لصفٍّ حملَ شاهداً صحيحاً (‏`residual_errors`).
- عددُ الأخطاء في التقرير يجب ألّا يقلّ عمّا تُظهره الصفوفُ فارغةً؛ وأيُّ خطأٍ لا صفَّ له يبقى مردوداً.
- شاهدٌ بلا نسبٍ CI مراجَع (‏أداةٌ ببصمتها · تشغيلة) يُردّ؛ وشاهدٌ مردودٌ يردّ الإحصاءَ كلَّه.
"""
import difflib
import hashlib
import math
import pathlib

FIELD = 'emptyWindowWhisper'
TOOL = 'tools/index_qa/ci_empty_window_whisper.py'
PAD_MS = 700
MIN_RATIO = 0.85          # تطابقُ الحروف المطبَّعة مع نصّ الآية
RIVAL_MARGIN = 0.10       # تفوّقٌ على أيّ آيةٍ أخرى من السورة
LEN_LO, LEN_HI = 0.75, 1.30
MIN_PROB = 0.50
SPAN_MIN = 0.60
MIN_LETTERS = 8           # أقصرُ من هذا لا يُحسم بالنصّ
MODEL = {'name': 'medium', 'engine': 'faster-whisper', 'version': '1.1.1',
         'precision': 'float32', 'beam': 5, 'language': 'ar'}
EMPTY_KEYS = ('fwd', 'dec', 'long')


def empties(row):
    h = row.get('heard') or {}
    return [k for k in EMPTY_KEYS if not (h.get(k) or '').strip()]


def _entry(idx, aid):
    return next((e for e in idx['entries'] if e['ayahId'] == aid), None)


def plan(idx, aid, total_ms):
    """نافذةُ الشاهد لآيةٍ — دالّةٌ واحدةٌ للمنتج والمتحقّق."""
    e = _entry(idx, aid)
    if e is None or e.get('startMs') is None or e.get('endMs') is None:
        raise ValueError('target has no entry')
    start, end = max(0, e['startMs'] - PAD_MS), min(total_ms, e['endMs'] + PAD_MS)
    if not 0 <= start < end <= total_ms or end - start > 120_000:
        raise ValueError('window outside file')
    return [start, end]


def surah_letters(riwaya, surah):
    """{آية: حروفُها المطبَّعة بلا مسافات} من نصّ المصحف القانونيّ للرواية."""
    from common import load_index, load_text, norm, surah_slice
    begin, stop, _ = surah_slice(load_index(), surah)
    return {i + 1: norm(t).replace(' ', '') for i, t in enumerate(load_text(riwaya)[begin:stop])}


def match(heard_text, letters, ayah):
    """(ok, تفصيل) لمطابقة نصّ مسموعٍ بآيةٍ مقابل سائر آيات السورة. دالّةٌ نقيّةٌ للاختبار."""
    from common import norm
    got = norm(heard_text or '').replace(' ', '')
    want = letters[ayah]
    if len(want) < MIN_LETTERS:
        return False, 'ayah too short to decide by text'
    if not got:
        return False, 'empty transcript'
    if not LEN_LO <= len(got) / len(want) <= LEN_HI:
        return False, 'transcript length differs from ayah'
    ratio = difflib.SequenceMatcher(None, got, want, autojunk=False).ratio()
    if ratio < MIN_RATIO:
        return False, f'ratio {ratio:.2f} below {MIN_RATIO}'
    for k, other in letters.items():
        if k == ayah:
            continue
        if other == want:
            return False, f'identical text in ayah {k}'
        r = difflib.SequenceMatcher(None, got, other, autojunk=False).ratio()
        if r > ratio - RIVAL_MARGIN:
            return False, f'transcript also resembles ayah {k} ({r:.2f} vs {ratio:.2f})'
    return True, f'ratio {ratio:.2f}'


def witness_error(proof, idx, aid):
    """None إن صحّ الشاهدُ للصفّ `aid`، وإلا نصُّ الردّ."""
    try:
        s, k = (int(x) for x in aid.split(':'))
        if (proof['target'] != aid or proof['canonicalTextChanged'] is not False
                or proof['sourceSha256'] != idx['audioSha256'][s - 1] or proof['model'] != MODEL):
            raise ValueError('wrong target, source, canonical text or model')
        total = proof['totalMs']
        window = plan(idx, aid, total)
        if proof['windowMs'] != window:
            raise ValueError('window differs from the candidate plan')
        words = proof['words']
        if not words or not isinstance(words, list):
            raise ValueError('empty witness')
        last, probs = window[0], []
        for w in words:
            p = w['p']
            if (not isinstance(w['w'], str) or not w['w'].strip() or not math.isfinite(p) or not 0 <= p <= 1
                    or not last <= w['s'] <= w['e'] <= window[1]):
                raise ValueError('invalid witness word')
            last = w['s']
            probs.append(p)
        if sum(probs) / len(probs) < MIN_PROB:
            raise ValueError('low word probability')
        e = _entry(idx, aid)
        if words[-1]['e'] - words[0]['s'] < SPAN_MIN * (e['endMs'] - e['startMs']):
            raise ValueError('witness covers too little of the entry')
        text = ' '.join(w['w'].strip() for w in words)
        if proof.get('transcript') != text:
            raise ValueError('transcript does not equal its words')
        ok, why = match(text, surah_letters(idx['riwaya'], s), k)
        if not ok:
            raise ValueError(why)
    except (KeyError, ValueError, TypeError, IndexError, ZeroDivisionError) as exc:
        return 'Empty-window whisper witness rejected: ' + str(exc)
    return None


def report_error(report, idx):
    """يُقرأ في `promote.census_gate`: كلُّ صفٍّ يحمل الشاهدَ يجب أن تكون نافذتُه فارغةً فعلاً وشاهدُه
    صحيحاً بنسب CI؛ وإلا يُردّ الإحصاءُ كلُّه."""
    tool = pathlib.Path(__file__).parents[1] / 'index_qa' / 'ci_empty_window_whisper.py'
    tool_sha = hashlib.sha256(tool.read_bytes()).hexdigest() if tool.exists() else None
    for row in report.get('sample', {}).get('rows', []):
        proof = row.get(FIELD)
        if proof is None:
            continue
        if not empties(row):
            return 'Empty-window witness attached to a row with no empty window'
        provenance = proof.get('provenance') or {}
        if (provenance.get('kind') != 'audio' or provenance.get('source') != 'ci'
                or not str(provenance.get('run_id') or '').isdigit()
                or provenance.get('tool') != TOOL or provenance.get('tool_sha') != tool_sha):
            return 'Empty-window witness lacks reviewed CI producer provenance'
        error = witness_error(proof, idx, row.get('aid'))
        if error:
            return error
    return None


def residual_errors(report):
    """عددُ النوافذ الفارغة التي لم يشهد لها شاهدٌ (‏يُستدعى بعد نجاح `report_error`). سالبٌ = تقريرٌ متناقض."""
    nerr = (report.get('sample') or {}).get('errors') or 0
    waived = sum(len(empties(r)) for r in (report.get('sample') or {}).get('rows') or [] if r.get(FIELD) is not None)
    return nerr - waived if nerr >= waived else -1
