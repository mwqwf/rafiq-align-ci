# -*- coding: utf-8 -*-
"""النسخةُ المودَعة لشاهد Whisper (‏ops/evidence/witness) — تُقبل ببصمة سجلّ التشغيلة وحدها (‏تدقيق 2026-12-01)."""
import hashlib
import io
import json
import zipfile

import pytest

import pin_heard as PH
import archive_witness as AW

RUN = "46588482563"
NAME = f"whisper-witness-s20-{RUN}"
W = {"surah": 20, "riwaya": "hafs", "sha256": "c4", "model": "large-v3", "computeType": "float32", "ayahs": {}}


def _zip(doc=W):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("whisper_s020.json", json.dumps(doc))
        z.writestr("witness.log", "x")
    return b.getvalue()


def _log(digest, name=NAME):
    return (f"2026Z SHA256 digest of uploaded artifact zip is {digest}\n"
            f"2026Z Artifact {name}.zip successfully finalized. Artifact ID 1\n")


def _logzip(text):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("0_witness.txt", text)
    return b.getvalue()


RUNOK = {"id": int(RUN), "path": PH.WITNESS_WORKFLOW, "status": "completed", "conclusion": "success",
         "repository": {"full_name": PH.REPO}, "head_repository": {"full_name": PH.REPO},
         "head_branch": "main", "event": "workflow_dispatch"}


def _gh(artifacts, log_text, zips=None):
    def gh(path, raw=False):
        if path.endswith(f"/runs/{RUN}"):
            return RUNOK
        if path.endswith("/artifacts"):
            return {"artifacts": artifacts}
        if path.endswith("/logs"):
            return _logzip(log_text)
        if "/artifacts/" in path and path.endswith("/zip"):
            return (zips or {})[path.split("/")[-2]]
        raise AssertionError(path)
    return gh


def test_artifact_present_unchanged(tmp_path):
    z = _zip()
    gh = _gh([{"name": NAME, "id": 7, "expired": False}], "", {"7": z})
    assert PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path) == W


def test_deleted_no_archive_refused(tmp_path):
    gh = _gh([], _log(hashlib.sha256(_zip()).hexdigest()))
    with pytest.raises(SystemExit, match="لا نسخةَ مودَعة"):
        PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path)


def test_deleted_archive_matching_digest_loads(tmp_path):
    z = _zip()
    (tmp_path / f"{NAME}.zip").write_bytes(z)
    gh = _gh([], _log(hashlib.sha256(z).hexdigest()))
    assert PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path) == W


def test_tampered_archive_refused(tmp_path):
    z = _zip()
    (tmp_path / f"{NAME}.zip").write_bytes(_zip(dict(W, model="small")))
    gh = _gh([], _log(hashlib.sha256(z).hexdigest()))
    with pytest.raises(SystemExit, match="≠ بصمة السجلّ"):
        PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path)


def test_digest_of_other_artifact_not_used(tmp_path):
    z = _zip()
    (tmp_path / f"{NAME}.zip").write_bytes(z)
    gh = _gh([], _log(hashlib.sha256(z).hexdigest(), name="whisper-witness-s21-" + RUN))
    with pytest.raises(SystemExit, match="لا بصمةَ مخرَجٍ"):
        PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path)


def test_ambiguous_two_digests_refused():
    t = _log("a" * 64) + _log("b" * 64)
    assert PH.logged_artifact_digest(t, NAME) is None


def test_failed_run_refused_even_with_archive(tmp_path):
    z = _zip()
    (tmp_path / f"{NAME}.zip").write_bytes(z)
    bad = dict(RUNOK, conclusion="failure")
    gh0 = _gh([], _log(hashlib.sha256(z).hexdigest()))
    gh = lambda p, raw=False: bad if p.endswith(f"/runs/{RUN}") else gh0(p, raw)  # noqa: E731
    with pytest.raises(SystemExit, match="شاهدٌ مردود"):
        PH.load_witness(RUN, 20, gh=gh, archive_dir=tmp_path)


def test_archive_tool_writes_only_matching(tmp_path):
    z = _zip()
    gh = _gh([{"name": NAME, "id": 7, "expired": False}], _log(hashlib.sha256(z).hexdigest()), {"7": z})
    f, sha = AW.archive(RUN, 20, gh=gh, out_dir=tmp_path)
    assert f.read_bytes() == z and sha == hashlib.sha256(z).hexdigest()
    gh2 = _gh([{"name": NAME, "id": 7, "expired": False}], _log("0" * 64), {"7": z})
    with pytest.raises(SystemExit, match="≠ بصمة السجلّ"):
        AW.archive(RUN, 20, gh=gh2, out_dir=tmp_path / "x")
    assert not (tmp_path / "x").exists()


def test_archive_tool_refuses_deleted(tmp_path):
    gh = _gh([], "")
    with pytest.raises(SystemExit, match="ما حُذف لا يُستعاد"):
        AW.archive(RUN, 20, gh=gh, out_dir=tmp_path)
