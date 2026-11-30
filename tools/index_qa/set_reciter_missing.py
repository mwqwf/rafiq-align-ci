#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يصحّح حقل `missingSurahs` في **مدخلٍ واحدٍ** من `catalog/reciters.json` — محسوباً من المصدر لا بيد.

    python tools/index_qa/set_reciter_missing.py --self-test
    python tools/index_qa/set_reciter_missing.py --riwaya warsh --reciter laghdaf_shinqiti   # عرضٌ فقط
    ... --yes

**لماذا (تدقيق 2026-11-30):** `missingSurahs` يقرؤه مولّدُ بيانات المصحف (‏QuranRafiq
`tools/site/build_mushaf_data.py`) «ما يغيب عند القارئ» من الصوت. laghdaf_shinqiti يحمل [3,71]
من وقت النسخ الأوّل، والملفّان الآن في المرآة (‏206) ومفهرسان بمداخلهما — فالحقلُ قديمٌ يُخفي سورتين مسموعتين.

## الحُرّاس
1. القيمةُ الجديدة = السورُ التي لا يردّ ملفُّها (‏`base + files[س−1]` أو `SSS.mp3`) بـ200 في HEAD — لا قيمةَ يكتبها المُطلِق.
2. ⭐ كلُّ سورةٍ لها مداخلُ في الفهرس المنشور يجب أن يكون ملفُّها 200 (‏وإلا الفهرسُ نفسُه معطوب ⇒ يُوقَف).
3. ⛔ لا يتغيّر في الكتالوج إلا الحقل (‏مقارنةٌ بايتاً بعد ردّ الحقل القديم)، ونسخةٌ احتياطيةٌ قبل الكتابة،
   وإعادةُ قراءة البصمة قبل الرفع، وقراءةٌ راجعة — كما في `set_reciter_files.py`.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import copy
import datetime as dt
import gzip
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from set_reciter_files import (CATALOG_KEY, BACKUP_PREFIX, dumps, find_row, head_ok)  # noqa: E402

_ABSENT = object()


def file_urls(row) -> list[str]:
    files = row.get("files") or [f"{s:03d}.mp3" for s in range(1, 115)]
    if len(files) != 114:
        raise ValueError("files ليست 114")
    return [row["base"] + n for n in files]


def apply(cat, riwaya, reciter, missing):
    new = copy.deepcopy(cat)
    row = find_row(new, riwaya, reciter)
    if missing:
        row["missingSurahs"] = sorted(missing)
    else:
        row.pop("missingSurahs", None)
    return new


def only_field_changed(old_cat, new_cat, riwaya, reciter) -> bool:
    a, b = copy.deepcopy(old_cat), copy.deepcopy(new_cat)
    find_row(a, riwaya, reciter).pop("missingSurahs", None)
    find_row(b, riwaya, reciter).pop("missingSurahs", None)
    return dumps(a) == dumps(b)


def indexed_without_audio(entries, missing) -> list[int]:
    have = {int(str(e["ayahId"]).split(":")[0]) for e in entries}
    return sorted(have & set(missing))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--riwaya")
    ap.add_argument("--reciter")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(self_test())
    if not (a.riwaya and a.reciter):
        sys.exit("⛔ يلزم --riwaya و--reciter")
    import promote                                        # noqa: PLC0415
    cl, bucket = promote.s3()
    old_raw = cl.get_object(Bucket=bucket, Key=CATALOG_KEY)["Body"].read()
    old_sha = hashlib.sha256(old_raw).hexdigest()
    cat = json.loads(old_raw)
    if dumps(cat) != old_raw:
        sys.exit("⛔ تسلسلُ الكتالوج الحيّ لا يطابق التسلسلَ المعتمد")
    row = find_row(cat, a.riwaya, a.reciter)
    urls = file_urls(row)
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(head_ok, urls))
    if any(c not in (200, 404, 403, 410) for c in codes):
        sys.exit(f"⛔ HEAD غيرُ حاسم: {[(i + 1, c) for i, c in enumerate(codes) if c not in (200, 404, 403, 410)][:5]}")
    missing = [i + 1 for i, c in enumerate(codes) if c != 200]
    raw = cl.get_object(Bucket=bucket, Key=f"timings/{a.riwaya}/{a.reciter}.jz")["Body"].read()
    ents = json.loads(gzip.decompress(raw)).get("entries") or []
    bad = indexed_without_audio(ents, missing)
    if bad:
        sys.exit(f"⛔ سورٌ مفهرسةٌ بلا ملفّ: {bad}")
    print(f"الحاليّ {row.get('missingSurahs')} ⇒ المقيس {missing} (HEAD 200 لـ{114 - len(missing)}/114)")
    new = apply(cat, a.riwaya, a.reciter, missing)
    if not only_field_changed(cat, new, a.riwaya, a.reciter):
        sys.exit("⛔ تغيّر غيرُ الحقل")
    if new == cat:
        print("لا تغيير")
        return
    if not a.yes:
        print("عرضٌ فقط — أضف --yes للكتابة")
        return
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bkey = f"{BACKUP_PREFIX}reciters.{stamp}.{old_sha}.json"
    cl.put_object(Bucket=bucket, Key=bkey, Body=old_raw, ContentType="application/json",
                  Metadata={"source-key": CATALOG_KEY, "source-sha256": old_sha}, IfNoneMatch="*")
    if hashlib.sha256(cl.get_object(Bucket=bucket, Key=bkey)["Body"].read()).hexdigest() != old_sha:
        sys.exit("⛔ فشل التحقق من النسخة الاحتياطية")
    print(f"✓ نسخةٌ احتياطية → {bkey}")
    live = cl.get_object(Bucket=bucket, Key=CATALOG_KEY)["Body"].read()
    if hashlib.sha256(live).hexdigest() != old_sha:
        sys.exit("⛔ تغيّر الكتالوج الحيّ أثناء العمل")
    body = dumps(new)
    cl.put_object(Bucket=bucket, Key=CATALOG_KEY, Body=body, ContentType="application/json")
    got = cl.get_object(Bucket=bucket, Key=CATALOG_KEY)["Body"].read()
    if hashlib.sha256(got).hexdigest() != hashlib.sha256(body).hexdigest():
        sys.exit("⛔ ما نزل يخالف ما رُفع")
    print(f"↑ كُتب {CATALOG_KEY} ({len(body)} بايت · كان {len(old_raw)}) → ✅")


def self_test() -> int:
    fails = []

    def ok(n, c):
        print(("✓ " if c else "✗ ") + n)
        if not c:
            fails.append(n)
    cat = {"riwayat": [{"id": "warsh", "reciters": [
        {"id": "l", "name": "ل", "base": "https://h/l/", "missingSurahs": [3, 71], "sourceNote": "n"},
        {"id": "o", "name": "غ", "base": "https://h/o/"}]}]}
    new = apply(cat, "warsh", "l", [])
    ok("قائمةٌ فارغة تنزع الحقل", "missingSurahs" not in new["riwayat"][0]["reciters"][0])
    ok("الأصل لم يُمسّ", cat["riwayat"][0]["reciters"][0]["missingSurahs"] == [3, 71])
    ok("لا يتغيّر إلا الحقل", only_field_changed(cat, new, "warsh", "l"))
    t = copy.deepcopy(new)
    t["riwayat"][0]["reciters"][1]["name"] = "x"
    ok("حارس: تغييرٌ آخر يُكشف", not only_field_changed(cat, t, "warsh", "l"))
    ok("قائمةٌ غيرُ فارغة تُكتب مرتّبة", apply(cat, "warsh", "o", [26, 2])["riwayat"][0]["reciters"][1]["missingSurahs"] == [2, 26])
    ok("حارس: سورةٌ مفهرسةٌ بلا ملفّ", indexed_without_audio([{"ayahId": "3:1"}, {"ayahId": "4:1"}], [3]) == [3])
    ok("روابطُ SSS.mp3 الافتراضية", file_urls({"base": "https://h/l/"})[2] == "https://h/l/003.mp3")
    print("— فشل:" if fails else "— كلّها نجحت", fails or "")
    return 1 if fails else 0


if __name__ == "__main__":
    main()
