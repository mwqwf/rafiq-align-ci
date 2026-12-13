# -*- coding: utf-8 -*-
"""اختباراتُ شاهد Whisper للنوافذ الفارغة: يقبل نصَّ الآية المطابقَ فقط، ويردّ الفراغَ والكاذبَ
والآيةَ الأخرى والمقطوعَ والمزيدَ وضعفَ الاحتمال والبصمةَ الخاطئة وغيابَ النسب."""
import copy
import hashlib
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'alignment'))
import empty_window_witness as X
from common import load_index, load_text, surah_slice

SHA = 'd' * 64
S = 105


def synthetic():
    begin, stop, _ = surah_slice(load_index(), S)
    refs = load_text('qalun')[begin:stop]
    entries, t = [], 1000
    for i, text in enumerate(refs):
        dur = 4000
        entries.append({'ayahId': f'{S}:{i + 1}', 'startMs': t, 'endMs': t + dur})
        t += dur + 400
    shas = ['a' * 64] * 114; shas[S - 1] = SHA
    return {'riwaya': 'qalun', 'audioSha256': shas, 'entries': entries}, t + 2000, refs


def proof_for(idx, total, refs, aid, text=None):
    k = int(aid.split(':')[1]); e = X._entry(idx, aid)
    words_txt = (text if text is not None else refs[k - 1]).split()
    n = len(words_txt); span = (e['endMs'] - e['startMs'])
    words = [{'w': w, 's': e['startMs'] + span * i // n, 'e': e['startMs'] + span * (i + 1) // n - 10, 'p': .8}
             for i, w in enumerate(words_txt)]
    return {'target': aid, 'sourceSha256': SHA, 'canonicalTextChanged': False, 'totalMs': total,
            'windowMs': X.plan(idx, aid, total), 'model': dict(X.MODEL), 'words': words,
            'transcript': ' '.join(w['w'] for w in words)}


class EmptyWindowWitnessTest(unittest.TestCase):
    def setUp(self):
        self.idx, self.total, self.refs = synthetic()
        self.aid = f'{S}:5'

    def err(self, proof, aid=None):
        return X.witness_error(proof, self.idx, aid or self.aid)

    def test_exact_ayah_text_is_accepted(self):
        self.assertIsNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid)))

    def test_small_orthographic_noise_is_accepted(self):
        # ‏Whisper يُخرج الإملاء بلا تشكيل وبهمزاتٍ مختلفة: التطبيعُ يحتمل ذلك
        txt = self.refs[4].replace('ٱ', 'ا')
        self.assertIsNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid, txt)))

    def test_empty_or_blank_witness_is_rejected(self):
        p = proof_for(self.idx, self.total, self.refs, self.aid); p['words'] = []; p['transcript'] = ''
        self.assertIsNotNone(self.err(p))
        p = proof_for(self.idx, self.total, self.refs, self.aid, 'ا ب ت')
        self.assertIsNotNone(self.err(p))

    def test_false_text_is_rejected(self):
        self.assertIsNotNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid,
                                                'سبحان الله وبحمده سبحان الله العظيم يا رب')))

    def test_another_ayah_of_the_surah_is_rejected(self):
        for k in (1, 2, 3, 4):
            p = proof_for(self.idx, self.total, self.refs, self.aid, self.refs[k - 1])
            self.assertIsNotNone(self.err(p), k)

    def test_truncated_or_padded_text_is_rejected(self):
        w = self.refs[4].split()
        self.assertIsNotNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid, ' '.join(w[:1]))))
        self.assertIsNotNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid,
                                                self.refs[4] + ' ' + self.refs[0])))

    def test_neighbour_plus_target_is_rejected(self):
        self.assertIsNotNone(self.err(proof_for(self.idx, self.total, self.refs, self.aid,
                                                self.refs[3] + ' ' + self.refs[4])))

    def test_integrity_guards(self):
        for mut in [lambda p, i: p.update(sourceSha256='f' * 64),
                    lambda p, i: p.update(canonicalTextChanged=True),
                    lambda p, i: p['model'].update(name='tiny'),
                    lambda p, i: p['model'].update(precision='int8'),
                    lambda p, i: p.update(windowMs=[0, p['windowMs'][1]]),
                    lambda p, i: p.update(transcript='نصٌّ آخر'),
                    lambda p, i: p['words'][0].update(p=.1) or [w.update(p=.1) for w in p['words']],
                    lambda p, i: p['words'][0].update(p=float('nan')),
                    lambda p, i: p['words'][0].update(s=-5),
                    lambda p, i: p['words'][-1].update(e=p['windowMs'][1] + 1),
                    lambda p, i: p.update(target='105:4')]:
            p, i = proof_for(self.idx, self.total, self.refs, self.aid), copy.deepcopy(self.idx)
            mut(p, i)
            self.assertIsNotNone(X.witness_error(p, i, self.aid))

    def test_span_must_cover_the_entry(self):
        p = proof_for(self.idx, self.total, self.refs, self.aid)
        e = X._entry(self.idx, self.aid)
        n = len(p['words']); step = 100
        for i, w in enumerate(p['words']):
            w['s'] = e['startMs'] + i * step; w['e'] = w['s'] + 50
        self.assertIsNotNone(self.err(p))

    def test_identical_text_ayah_is_rejected(self):
        # ‏آيتان بنصٍّ واحد لا يُحسم موضعُهما بالنصّ: تُردّ (‏الرحمن 55 مثلاً)
        letters = {1: 'فباي الاء ربكما تكذبان', 2: 'فباي الاء ربكما تكذبان', 3: 'ابحث عن شيء اخر تماما'}
        self.assertFalse(X.match('فبأي آلاء ربكما تكذبان', letters, 1)[0])

    def test_report_requires_ci_provenance_and_a_really_empty_row(self):
        tool = pathlib.Path(X.__file__).parents[1] / 'index_qa' / 'ci_empty_window_whisper.py'
        self.assertTrue(tool.exists())
        proof = proof_for(self.idx, self.total, self.refs, self.aid)
        row = {'aid': self.aid, 'kind': 'بريء', 'heard': {'fwd': 'x', 'dec': 'y', 'long': ''}, X.FIELD: proof}
        report = {'sample': {'errors': 1, 'rows': [row, {'aid': f'{S}:4', 'heard': {'fwd': 'a', 'dec': 'a', 'long': 'a'}}]}}
        self.assertIn('provenance', X.report_error(report, self.idx))
        proof['provenance'] = {'kind': 'audio', 'source': 'ci', 'run_id': '1', 'tool': X.TOOL,
                               'tool_sha': hashlib.sha256(tool.read_bytes()).hexdigest()}
        self.assertIsNone(X.report_error(report, self.idx))
        self.assertEqual(X.residual_errors(report), 0)
        for bad in ({'source': 'local'}, {'run_id': 'abc'}, {'tool_sha': '0' * 64}, {'kind': 'x'}):
            r = copy.deepcopy(report); r['sample']['rows'][0][X.FIELD]['provenance'].update(bad)
            self.assertIsNotNone(X.report_error(r, self.idx), bad)
        r = copy.deepcopy(report); r['sample']['rows'][0]['heard']['long'] = 'مسموع'
        self.assertIsNotNone(X.report_error(r, self.idx))          # لا نافذةَ فارغةً ليشهد لها

    def test_unwitnessed_errors_stay_and_inconsistent_report_fails(self):
        empty = {'fwd': 'x', 'dec': '', 'long': ''}
        proof = proof_for(self.idx, self.total, self.refs, self.aid)
        rep = {'sample': {'errors': 3, 'rows': [{'aid': self.aid, 'heard': dict(empty), X.FIELD: proof}]}}
        self.assertEqual(X.residual_errors(rep), 1)                 # ‏خطأٌ ثالثٌ بلا صفٍّ يبقى
        rep['sample']['errors'] = 1
        self.assertEqual(X.residual_errors(rep), -1)                # ‏تقريرٌ ينقص عدُّه عمّا يظهر
        rep = {'sample': {'errors': 2, 'rows': [{'aid': self.aid, 'heard': dict(empty)}]}}
        self.assertEqual(X.residual_errors(rep), 2)                 # ‏بلا شاهدٍ لا يُسقَط شيء


if __name__ == '__main__':
    unittest.main()
