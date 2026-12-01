#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""إيداعُ مخرَج شاهد Whisper في المستودع (‏ops/evidence/witness/) ليبقى دليلُ الإعفاء قائماً إن حُذف مخرَجُ Actions.

    python tools/index_qa/archive_witness.py <تشغيلة>:<سورة> [...]

السبب (‏تدقيق 2026-12-01): مخرجاتُ شهود إعفاء TIMING_UNDER_REPAIR (‏مثل 43722327637 و42823203274) وُجدت محذوفةً قبل
انقضاء retention-days: 90، فانكسر الإعفاء وظهر نقصٌ غير مبرَّر (kyat 2.6% · a_alshahhat 2.2%).
يُنزَّل zip المخرَج **بايتاً** ويُقارَن sha256 ببصمة `upload-artifact` في سجلّ التشغيلة؛ ولا يُكتب إلا ما طابق.
والقارئ (‏`pin_heard.load_witness`) يعيد الفحصَ نفسَه عند القراءة، فالنسخةُ المودَعة لا تُصدَّق بوجودها.
لا دلوَ ولا كلفة Cloudflare: ملفّاتٌ صغيرة (‏~2–4 ك.ب) في المستودع العامّ.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pin_heard as PH  # noqa: E402


def archive(run_id, surah, gh=None, out_dir=None):
    gh = gh or PH._gh_api
    why = PH.witness_run_error(run_id, gh(f"repos/{PH.REPO}/actions/runs/{run_id}"))
    if why:
        raise SystemExit(f"⛔ {why}")
    name = f"whisper-witness-s{int(surah)}-{run_id}"
    arts = [a for a in gh(f"repos/{PH.REPO}/actions/runs/{run_id}/artifacts").get("artifacts", [])
            if a.get("name") == name and not a.get("expired")]
    if len(arts) != 1:
        raise SystemExit(f"⛔ {name}: لا مخرَجَ واحداً قائماً ({len(arts)}) — ما حُذف لا يُستعاد")
    blob = gh(f"repos/{PH.REPO}/actions/artifacts/{arts[0]['id']}/zip", raw=True)
    want = PH.logged_artifact_digest(PH.run_log_text(run_id, gh), name)
    got = hashlib.sha256(blob).hexdigest()
    if not want or got != want:
        raise SystemExit(f"⛔ {name}: بصمةُ المنزَّل {got[:12]} ≠ بصمة السجلّ {str(want)[:12]}")
    if not isinstance(PH._witness_from_zip(blob, surah), dict):
        raise SystemExit(f"⛔ {name}: لا ملفَّ شاهدٍ للسورة {surah}")
    d = Path(out_dir) if out_dir else PH.WITNESS_ARCHIVE
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{name}.zip"
    f.write_bytes(blob)
    return f, got


def main():
    if len(sys.argv) < 2:
        sys.exit("الاستعمال: archive_witness.py <تشغيلة>:<سورة> [...]")
    for a in sys.argv[1:]:
        run, s = a.split(":")
        f, sha = archive(run, int(s))
        print(f"✅ {f.name} · sha256 {sha[:16]}… = سجلّ التشغيلة")


if __name__ == "__main__":
    main()
