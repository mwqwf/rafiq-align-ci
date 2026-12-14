# -*- coding: utf-8 -*-
"""تشخيصُ خطّة محرّك السماع لسورةٍ واحدة — قراءةٌ فقط، لا يكتب شيئاً (‏2026-12-14).

الاستعمال: heard_probe.py <مفتاح منشور> <سورة> <من>-<إلى>
يطبع صفوفَ heard_gate (‏البدءُ المنشور · المرساة · الحالة) لنطاق الآيات، ثمّ خطّةَ plan_surah بآيات الشاهد والاستثناء
المسجّلة للعنصر في ops/heard_engine/state.json. لا يمسّ الدلوَ ولا الحالة."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "index_qa"))

import heard_engine as E                                         # noqa: E402


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 3:
        sys.exit(__doc__)
    return E.main(["probe", f"{argv[0]}@{argv[1]}@{argv[2]}"])


if __name__ == "__main__":
    sys.exit(main())
