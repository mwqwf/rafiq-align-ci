"""شاهدُ Whisper medium للنوافذ الفارغة في تقرير الإحصاء — يكتب `emptyWindowWhisper` في الصفّ ولا يغيّر حكمَه.

⭐ لكلّ صفٍّ في تقرير `state-census/` فرغ فيه تفريغُ نافذةٍ (‏fwd/dec/long): تُقاس نافذةُ آيته (‏من المرشّح
± `PAD_MS`) بـWhisper medium float32 على PCM الأصليّ ببصمته، وتُقبل **فقط** إن صحّ `empty_window_witness.witness_error`
(‏مطابقةٌ صارمةٌ لنصّ الآية ولا تشبه غيرَها). والمردودُ يُسجَّل في التشخيص ولا يُكتب. التقريرُ الأصليُّ يُؤرشف في
`state-census-original/` ويُكتب الجديدُ بشرط ETag. `--dry-run` يقيس ولا يكتب.
⛔ لا يرقّي ولا يخفض عتبةً ولا يعطّل حارساً؛ وعددُ `errors` في التقرير لا يُمسّ (‏الحارسُ يطرح الموثَّقَ منه).
"""
import argparse
import copy
import gzip
import hashlib
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'alignment_v3'))
import promote as P                     # noqa: E402
import run as R                         # noqa: E402
import empty_window_witness as X        # noqa: E402

def _download(url, expected_sha, cache, mirror_url=None):
    """يُنزَّل بآليّة الإحصاء نفسِها (‏`run._local_audio`: مرآةُ الدلو إن طابق حجمُها المصدرَ وإلا المصدر)،
    ثمّ تُطابَق البصمةُ بـ`audioSha256` — وما خالف يُردّ مع البصمتين في الرسالة."""
    path = pathlib.Path(R._local_audio(url))
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != expected_sha and mirror_url:
        # ⭐ مرآةُ الدلو قد تحفظ بايتات الأصل التي حوذي عليها الفهرس بعد أن تغيّر الملفّ عند الناشر؛
        #    تُقبل **فقط** إن طابقت بصمتُها audioSha256 كاملةً (الشرطُ الصارمُ نفسُه لا مُرخًى).
        import urllib.request                                            # noqa: PLC0415
        try:
            rq = urllib.request.Request(mirror_url, headers={'User-Agent': 'Mozilla/5.0 (rafiq-ewh)'})
            data = urllib.request.urlopen(rq, timeout=180).read()
            if hashlib.sha256(data).hexdigest() == expected_sha:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_bytes(data)
                print('بايتاتُ الأصل من مرآة الدلو بالبصمة المحاذى عليها', mirror_url, flush=True)
                return cache
        except Exception as exc:                                         # noqa: BLE001
            print('مرآة الدلو لم تُجدِ:', str(exc)[:120], flush=True)
    if got != expected_sha:
        raise ValueError(f'Indexed source audio changed (sha256 {got[:12]} != audioSha256 {expected_sha[:12]})')
    return path


ACCEPTED_GATE_PREFIXES = ('في الإحصاء', 'الإحصاءُ لم يحكم')


def transcribe(model, pcm, window):
    import numpy as np                                                   # noqa: PLC0415
    s, e = window
    seg = np.asarray(pcm[s * 16:e * 16], dtype=np.float32)
    segs, _ = model.transcribe(seg, language=X.MODEL['language'], beam_size=X.MODEL['beam'], word_timestamps=True,
                               condition_on_previous_text=False, vad_filter=False, temperature=0.0)
    return [{'w': w.word.strip(), 's': s + int(w.start * 1000), 'e': s + int(w.end * 1000),
             'p': round(float(w.probability), 4)} for sg in segs for w in (sg.words or []) if w.word.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--key', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if not a.key.startswith('timings-staging/') or a.key.count('/') != 2 or not a.key.endswith('.jz'):
        raise ValueError('Explicit staging key required')
    cl, bucket = P.s3()
    body = cl.get_object(Bucket=bucket, Key=a.key)['Body'].read()
    idx = json.loads(gzip.decompress(body)); sha = hashlib.sha256(body).hexdigest()
    state = 'state-census/' + a.key.replace('/', '_') + '.json'
    response = cl.get_object(Bucket=bucket, Key=state)
    original = response['Body'].read(); report = json.loads(original)
    if report.get('sha256') != sha:
        raise ValueError('Census report is for another sha256')
    gate = P.census_gate(cl, bucket, a.key, sha, idx)
    if gate and not gate.startswith(ACCEPTED_GATE_PREFIXES):
        raise ValueError('Census is rejected for a reason other than empty windows: ' + gate)
    R.MIRROR.update({'riwaya': idx.get('riwaya'), 'reciter': idx.get('reciterId'), 'used': {}})
    todo = [r for r in report['sample']['rows'] if X.empties(r) and X.FIELD not in r]
    out = ROOT / (a.out or f'ops/out/empty-window-whisper-{sha[:8]}.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    diag = {'key': a.key, 'sha256': sha, 'dryRun': a.dry_run, 'empty': len(todo), 'accepted': [], 'rejected': {},
            'transcripts': {}, 'productionChanged': False}
    from faster_whisper import WhisperModel                              # noqa: PLC0415
    model = WhisperModel('medium', device='cpu', compute_type='float32', cpu_threads=os.cpu_count() or 2)
    tool_sha = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
    provenance = {'kind': 'audio', 'source': 'ci', 'run_id': os.environ.get('GITHUB_RUN_ID', ''),
                  'run_sha': os.environ.get('GITHUB_SHA', ''), 'tool': X.TOOL, 'tool_sha': tool_sha}
    pcm_cache, changed = {}, []
    for r in todo:
        aid = r['aid']; s = int(aid.split(':')[0])
        try:
            e = X._entry(idx, aid)
            source, source_sha = e['fileRef'], idx['audioSha256'][s - 1]
            if s not in pcm_cache:
                riw, rid = pathlib.Path(a.key).parent.name, pathlib.Path(a.key).name.split('.')[0]
                mirror = os.environ.get('R2_PUBLIC', 'https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev') + f'/audio/{riw}/{rid}/{s:03d}.mp3'
                path = _download(source, source_sha, ROOT / 'scratch' / 'empty-window' / (source_sha + pathlib.Path(source).suffix), mirror)
                pcm_cache = {s: R._full_decode_pcm(path)}
            pcm = pcm_cache[s]; total = len(pcm) // 16
            window = X.plan(idx, aid, total)
            words = transcribe(model, pcm, window)
        except Exception as exc:                                         # noqa: BLE001 — صفٌّ لا يُسقط البقيّة
            diag['rejected'][aid] = 'measure: ' + str(exc)[:200]; continue
        text = ' '.join(w['w'] for w in words)
        diag['transcripts'][aid] = text
        proof = {'target': aid, 'sourceSha256': source_sha, 'canonicalTextChanged': False, 'totalMs': total,
                 'windowMs': window, 'model': dict(X.MODEL), 'words': words, 'transcript': text}
        error = X.witness_error(proof, idx, aid)
        print(aid, window, repr(text), '=>', error or 'مقبول', flush=True)
        if error:
            diag['rejected'][aid] = error; continue
        proof['provenance'] = dict(provenance)
        diag['accepted'].append(aid); changed.append((r, proof))
    out.write_text(json.dumps(diag, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in diag.items() if k != 'transcripts'}, ensure_ascii=False), flush=True)
    if a.dry_run or not changed:
        return
    original_sha = hashlib.sha256(original).hexdigest()
    archive = 'state-census-original/' + a.key.replace('/', '_') + '/' + original_sha + '.json'
    try:
        archived = cl.get_object(Bucket=bucket, Key=archive)['Body'].read()
    except cl.exceptions.NoSuchKey:
        cl.put_object(Bucket=bucket, Key=archive, Body=original, ContentType='application/json', IfNoneMatch='*')
    else:
        if hashlib.sha256(archived).hexdigest() != original_sha:
            raise ValueError('Original census archive does not match unchanged bytes')
    for row, proof in changed:
        row[X.FIELD] = proof
    report.setdefault('emptyWindowOriginal', []).append({'key': archive, 'sha256': original_sha,
                                                         'rows': [r['aid'] for r, _ in changed]})
    report['ts'] = time.time()
    cl.put_object(Bucket=bucket, Key=state, Body=json.dumps(report, ensure_ascii=False).encode(),
                  ContentType='application/json', IfMatch=response['ETag'])
    diag['productionChanged'] = True; diag['originalReport'] = archive
    out.write_text(json.dumps(diag, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'productionChanged': True, 'accepted': len(changed), 'rejected': len(diag['rejected'])},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
