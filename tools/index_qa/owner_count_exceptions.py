#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""استثناءاتُ المالك الصريحة لعدّ count55 (‏ops/OWNER_COUNT_EXCEPTIONS.json · t19u · 2026-11-28).

لا تُغيّر قاعدةَ «≥100 خريطةٍ» لأحد؛ تُسقط شرطَ الخرائط وحدَه عن قارئٍ مسمّىً بقرارٍ نصّيّ من المالك، بحدٍّ أدنى لا يهبط عنه
(‏`min_maps_floor`) وبإبقاء فحص الانحراف (‏`max_drift_s` = 60ث) سارياً. أيُّ صفٍّ بلا `owner_decision` أو بنطاقٍ غير `min_maps`
يُردّ كلُّه (‏SystemExit).
"""
from __future__ import annotations

import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "ops" / "OWNER_COUNT_EXCEPTIONS.json"
DRIFT_S = 60
GLOBAL_MIN_MAPS = 100


def load(path=PATH):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for r in rows:
        k = r.get("reciter_key")
        if not k or r.get("waives") != "min_maps" or not r.get("owner_decision") or not r.get("owner_text"):
            raise SystemExit(f"⛔ استثناءٌ غيرُ صالح: {r.get('reciter_key')}")
        if int(r.get("max_drift_s", 0)) != DRIFT_S:
            raise SystemExit(f"⛔ {k}: فحصُ الانحراف يجب أن يبقى {DRIFT_S}ث")
        fl = int(r.get("min_maps_floor", 0))
        if not 0 < fl < GLOBAL_MIN_MAPS or not r.get("declared_drop_surahs"):
            raise SystemExit(f"⛔ {k}: حدٌّ أدنى للخرائط وسورٌ معلنة مطلوبان")
        if k in out:
            raise SystemExit(f"⛔ {k}: صفٌّ مكرّر")
        out[k] = r
    return out


def counts(key, maps, worst_drift_s, exceptions=None):
    """هل يُعدّ القارئ مؤكَّداً؟ (‏ok، سببُ الرفض أو وسمُ الاستثناء)."""
    ex = (load() if exceptions is None else exceptions).get(key)
    if worst_drift_s > DRIFT_S:
        return False, f"انحراف {worst_drift_s}ث > {DRIFT_S}"
    if maps >= GLOBAL_MIN_MAPS:
        return True, ""
    if ex and maps >= int(ex["min_maps_floor"]):
        return True, f"استثناء المالك {ex['owner_decision']}"
    return False, f"خرائط={maps} < {GLOBAL_MIN_MAPS}"
