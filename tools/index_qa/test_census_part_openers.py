# -*- coding: utf-8 -*-
"""كلُّ مطلعٍ يُقاس في جزءٍ واحدٍ من الإحصاء المتوازي (‏تدقيق 2026-12-01، a_binaoun 46604047337)."""
import itertools

import pytest

import run as R
import ci_census_parts as C


@pytest.mark.parametrize("openers,census", [
    ([2, 3, 7, 10, 11, 12, 13, 14, 15, 19, 20, 26], [3, 9, 13, 14, 23, 26, 28, 30]),
    ([2, 29], [2]),
    ([5, 6], [40, 41]),
    ([], [1, 2]),
])
def test_partition_exact_once(openers, census):
    parts = {s: R.part_openers(openers, str(s), census) for s in census}
    got = list(itertools.chain.from_iterable(parts.values()))
    assert sorted(got) == sorted(openers)                  # لا يضيع مطلع
    assert len(got) == len(set(got))                       # ولا يُقاس مرّتين


def test_own_surah_opener_measured_by_own_part():
    assert 13 in R.part_openers([2, 13], "13", [3, 13])
    assert 13 not in R.part_openers([2, 13], "3", [3, 13])


def test_non_part_context_unchanged():
    assert R.part_openers([2, 3], "", [3]) == [2, 3]
    assert R.part_openers([2, 3], "99", [3]) == [2, 3]


def test_union_guard_kept():
    src = (R.Path(C.__file__)).read_text(encoding="utf-8")
    assert "Inconsistent duplicated opener measurements" in src


def test_wired_in_audit():
    src = (R.Path(R.__file__)).read_text(encoding="utf-8")
    assert 'openers = part_openers(openers, os.environ.get("QA_CENSUS_SURAHS", ""), _P.census_surahs(idx))' in src
