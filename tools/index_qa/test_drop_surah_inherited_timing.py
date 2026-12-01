# -*- coding: utf-8 -*-
"""تجديدُ دليل حجبٍ مؤقّتٍ موروث (‏--timing-evidence-inherited، تدقيق 2026-12-01): يُكتب سجلُّ timingRepair لسورةٍ
معلَنةٍ سلفاً بـTIMING_UNDER_REPAIR إن اجتاز evidence_error على الأصل — ولا يُمسّ إعلانٌ ولا مدخل."""
import json
from unittest import mock

import pytest

import drop_surah as D
import timing_repair

TUR = {"op": "drop_surah", "reasonCode": "TIMING_UNDER_REPAIR", "reason": "r", "reasonUser": "u"}
IDX = {"entries": [{"ayahId": "1:1"}, {"ayahId": "21:1"}], "audioSha256": ["x"] * 114}
PRIOR = {"28": dict(TUR), "21": {"op": "declare_gap", "reasonCode": "TIMING_UNDER_REPAIR"},
         "6": {"op": "drop_surah", "reasonCode": "SOURCE_TRUNCATED"}}
REC = {"probes": [1], "witnesses": {"1": {}, "2": {}}}


def _f(tmp_path, ev):
    p = tmp_path / "ev.json"
    p.write_text(json.dumps(ev), encoding="utf-8")
    return str(p)


def test_no_file_no_change():
    assert D._inherited_timing_evidence(IDX, PRIOR, [8], None) == {}


def test_valid_inherited_record_written(tmp_path):
    with mock.patch.object(timing_repair, "evidence_error", return_value=None) as m:
        out = D._inherited_timing_evidence(IDX, PRIOR, [8], _f(tmp_path, {"28": REC}))
    assert out == {"28": REC}
    assert m.call_args[0][1] == 28


@pytest.mark.parametrize("ev,tag", [
    ({"8": REC}, "not_inherited"),          # السورة تُسقط الآن ⇒ بابها --timing-evidence
    ({"30": REC}, "code"),                  # غيرُ معلَنة
    ({"21": REC}, "code"),                  # declare_gap لا drop_surah
    ({"6": REC}, "code"),                   # رمزٌ آخر
    ({}, "empty"),
])
def test_guards(tmp_path, ev, tag):
    with mock.patch.object(timing_repair, "evidence_error", return_value=None):
        with pytest.raises(SystemExit, match=rf"\[inherited_ev:{tag}\]"):
            D._inherited_timing_evidence(IDX, PRIOR, [8], _f(tmp_path, ev))


def test_has_entries_refused(tmp_path):
    pr = dict(PRIOR, **{"1": dict(TUR)})
    with mock.patch.object(timing_repair, "evidence_error", return_value=None):
        with pytest.raises(SystemExit, match=r"\[inherited_ev:has_entries\]"):
            D._inherited_timing_evidence(IDX, pr, [8], _f(tmp_path, {"1": REC}))


def test_evidence_must_pass(tmp_path):
    with mock.patch.object(timing_repair, "evidence_error", return_value="الشاهد 1: تعذّر تحميلُه"):
        with pytest.raises(SystemExit, match=r"\[inherited_ev:evidence\]"):
            D._inherited_timing_evidence(IDX, PRIOR, [8], _f(tmp_path, {"28": REC}))


def test_flag_wired_into_main():
    src = (D.Path(D.__file__)).read_text(encoding="utf-8")
    assert "--timing-evidence-inherited" in src
    assert "_timing_all.update(_inh_ev)" in src
