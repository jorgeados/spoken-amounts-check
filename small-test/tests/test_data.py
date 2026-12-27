import json

import pytest

from speechaudio import data, settings

needs_data = pytest.mark.skipif(not settings.METADATA.exists(), reason="the public data is not on this computer")


def row(name, domain="finance_billing", scenario="invoice_question"):
    return {"audio_id": name, "file_name": f"audio/{name}.wav", "duration": 1.0, "domain": domain, "scenario": scenario,
            "difficulty": "light", "speaker": {"id": "s1", "accent": "x"},
            "transcripts": {"canonical": "$5", "acoustic": "five dollars"}}


def test_the_loader_refuses_healthcare(tmp_path):
    rows = [row("a"), row("b", domain="healthcare_admin"), row("c", domain="dense_mixed_stress",
                                                              scenario="clinic_billing_call")]
    path = tmp_path / "metadata.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows))
    assert [r.id for r in data.recordings(path)] == ["a"]


@needs_data
def test_the_real_files_give_262_recordings_and_no_healthcare():
    rows = data.recordings()
    assert len(rows) == 262
    assert not {r.domain for r in rows} & {"healthcare_admin"}
    raw = [json.loads(line) for line in settings.METADATA.read_text(encoding="utf-8").splitlines()]
    healthcare = {r["audio_id"] for r in raw
                  if r["domain"] == "healthcare_admin" or r["scenario"] == "clinic_billing_call"}
    assert len(healthcare) == 38
    assert not healthcare & {r.id for r in rows}


@needs_data
def test_every_released_system_counts_once_and_holds_the_same_recordings():
    _, released = data.released()
    assert len(released.systems) == len({s.id for s in released.systems}) == 28
    assert {item.id for item in released.items} == {r.id for r in data.recordings()}
    assert all(len(item.transcripts) == 28 for item in released.items)
