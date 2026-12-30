"""Automated unit and API integration tests for ClearChart."""

from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import app
from backend.chatbot import answer_question
from backend.parser import parse_and_translate_report
from backend.sample_reports import SAMPLE_REPORTS


def test_health_and_samples():
    client = app.test_client()
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "ok"
    assert data["labs_indexed"] >= 25
    assert data["terms_indexed"] >= 80

    r2 = client.get("/api/samples")
    assert r2.status_code == 200
    assert len(r2.get_json()["samples"]) == 4


def test_all_sample_reports_parse_cleanly():
    for sample in SAMPLE_REPORTS:
        for level in ("simple", "standard", "detailed"):
            result = parse_and_translate_report(sample["text"], reading_level=level)
            assert result["overview"]
            assert result["sections"]
            assert result["doctor_questions"]
            assert result["stats"]["terms_translated"] > 0
            # None of the 4 reassuring/routine samples should falsely trigger emergency red flags
            assert result["red_flags"] == [], f"Unexpected red flag in {sample['id']}: {result['red_flags']}"


def test_annual_labs_extraction_and_status():
    sample = next(s for s in SAMPLE_REPORTS if s["id"] == "annual-labs")
    r = parse_and_translate_report(sample["text"], reading_level="simple")
    by_id = {lab["id"]: lab for lab in r["labs"]}

    assert r["stats"]["total_labs"] >= 20
    assert by_id["hba1c"]["status"] == "high"
    assert by_id["ldl cholesterol"]["status"] == "high"
    assert by_id["ferritin"]["status"] == "low"
    assert by_id["vitamin d"]["status"] == "low"
    assert by_id["potassium"]["status"] == "normal"
    assert by_id["egfr"]["status"] == "normal"
    assert 0 <= by_id["hba1c"]["gauge_pct"] <= 100


def test_negation_aware_red_flags():
    reassuring = "CXR shows clear lung fields. No pneumothorax is seen. Pulmonary embolism considered unlikely."
    res_ok = parse_and_translate_report(reassuring)
    assert res_ok["red_flags"] == []

    urgent = "Findings: Acute pulmonary embolism identified in right main pulmonary artery. Potassium: 6.4 mmol/L (Ref: 3.5-5.1) H"
    res_flag = parse_and_translate_report(urgent)
    assert res_flag["urgency"] == "prompt"
    assert len(res_flag["red_flags"]) >= 2


def test_medications_decoder():
    sample = next(s for s in SAMPLE_REPORTS if s["id"] == "ed-discharge")
    r = parse_and_translate_report(sample["text"])
    assert len(r["medications"]) >= 2
    joined = " ".join(m["plain"].lower() for m in r["medications"])
    assert "by mouth" in joined
    assert "as needed" in joined


def test_chatbot_intents():
    sample = next(s for s in SAMPLE_REPORTS if s["id"] == "annual-labs")
    report = parse_and_translate_report(sample["text"])

    r1 = answer_question("Summarize my report in 3 bullet points", report)
    assert "bullet" in r1["answer"].lower() or "-" in r1["answer"]

    r2 = answer_question("Explain my LDL cholesterol", report)
    assert "146" in r2["answer"]

    r3 = answer_question("Should I be worried?", report)
    assert "no" in r3["answer"].lower() or "not" in r3["answer"].lower()

    r4 = answer_question("What does unremarkable mean?", report)
    assert "normal" in r4["answer"].lower()

    r5 = answer_question("What questions should I ask my doctor?", report)
    assert "1." in r5["answer"]


def test_api_translate_chat_upload_and_glossary():
    client = app.test_client()

    # Translate
    sample_text = SAMPLE_REPORTS[2]["text"]  # abdominal ultrasound
    t = client.post("/api/translate", json={"text": sample_text, "reading_level": "simple"})
    assert t.status_code == 200
    parsed = t.get_json()
    assert any(h["term"] == "hepatic steatosis" for h in parsed["glossary_hits"])
    assert any(h["term"] == "cholelithiasis" for h in parsed["glossary_hits"])

    # Chat
    c = client.post(
        "/api/chat",
        json={"question": "What does cholelithiasis mean?", "report": parsed, "history": []},
    )
    assert c.status_code == 200
    assert "gallstones" in c.get_json()["answer"].lower()

    # Upload .txt
    u = client.post(
        "/api/upload",
        data={
            "file": (io.BytesIO(sample_text.encode("utf-8")), "ultrasound.txt"),
            "reading_level": "standard",
        },
        content_type="multipart/form-data",
    )
    assert u.status_code == 200
    assert u.get_json()["filename"] == "ultrasound.txt"

    # Glossary
    g = client.get("/api/glossary")
    assert g.status_code == 200
    assert len(g.get_json()["terms"]) >= 80
    assert len(g.get_json()["labs"]) >= 25

    # Frontend index serves properly
    idx = client.get("/")
    assert idx.status_code == 200
    assert b"ClearChart" in idx.data


def test_empty_input_errors():
    client = app.test_client()
    r = client.post("/api/translate", json={"text": "   "})
    assert r.status_code == 400
    r2 = client.post("/api/chat", json={"question": "hi", "report": {}})
    assert r2.status_code == 400


if __name__ == "__main__":
    tests = [
        test_health_and_samples,
        test_all_sample_reports_parse_cleanly,
        test_annual_labs_extraction_and_status,
        test_negation_aware_red_flags,
        test_medications_decoder,
        test_chatbot_intents,
        test_api_translate_chat_upload_and_glossary,
        test_empty_input_errors,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"\nAll {len(tests)} tests passed!")
