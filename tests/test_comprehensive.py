"""Comprehensive unit, boundary, security, schema, and differential tests for ClearChart."""

from __future__ import annotations

import io
import json
import re
import sys
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import app
from backend.chatbot import answer_question
from backend.medical_knowledge import (
    GENERAL_FAQS,
    JARGON_DICTIONARY,
    LAB_DATABASE,
    URGENT_TERMS,
)
from backend.parser import (
    _compute_lab_status,
    _parse_ref_range,
    detect_red_flags,
    extract_labs,
    extract_text_from_upload,
    find_jargon_matches,
    flesch_kincaid_grade,
    parse_and_translate_report,
    translate_text_plain,
)
from backend.sample_reports import SAMPLE_REPORTS


class TestKnowledgeBaseSchema(unittest.TestCase):
    """Validate integrity of every entry in LAB_DATABASE, JARGON_DICTIONARY, and URGENT_TERMS."""

    def test_lab_database_schema_and_bounds(self):
        seen_aliases: dict[str, str] = {}
        for canon, meta in LAB_DATABASE.items():
            for field in ("name", "aliases", "unit", "category", "simple", "standard", "detailed"):
                self.assertIn(field, meta, f"Lab '{canon}' missing field '{field}'")
                self.assertTrue(meta[field], f"Lab '{canon}' has empty '{field}'")
            self.assertIsInstance(meta["aliases"], list)
            low, high = meta.get("low"), meta.get("high")
            crit_low, crit_high = meta.get("critical_low"), meta.get("critical_high")
            if low is not None and high is not None:
                self.assertLess(low, high, f"Lab '{canon}': low ({low}) must be < high ({high})")
            if crit_low is not None and low is not None:
                self.assertLess(crit_low, low, f"Lab '{canon}': crit_low must be < low")
            if crit_high is not None and high is not None:
                self.assertGreater(crit_high, high, f"Lab '{canon}': crit_high must be > high")
            for alias in meta["aliases"]:
                key = alias.lower().strip()
                self.assertNotIn(
                    key,
                    seen_aliases,
                    f"Duplicate alias '{key}' shared by '{seen_aliases.get(key)}' and '{canon}'",
                )
                seen_aliases[key] = canon

    def test_jargon_dictionary_no_duplicates_and_complete(self):
        seen: set[str] = set()
        for entry in JARGON_DICTIONARY:
            term = entry["term"].strip().lower()
            self.assertNotIn(term, seen, f"Duplicate jargon term: '{term}'")
            seen.add(term)
            self.assertTrue(entry["plain"].strip(), f"Empty plain text for '{term}'")
            self.assertTrue(entry["category"].strip(), f"Empty category for '{term}'")
            self.assertTrue(entry["detail"].strip(), f"Empty detail for '{term}'")

    def test_general_faqs_complete(self):
        self.assertGreaterEqual(len(GENERAL_FAQS), 5)
        for faq in GENERAL_FAQS:
            self.assertTrue(faq["q"].strip())
            self.assertTrue(faq["a"].strip())
            self.assertTrue(faq["tags"])


class TestParserUnitAndBoundary(unittest.TestCase):
    """Parameter and boundary-condition unit tests for parser helpers."""

    def test_parse_ref_range_formats(self):
        cases = [
            ("70-99", (70.0, 99.0)),
            ("4.0–5.6", (4.0, 5.6)),
            ("0.60 — 1.10", (0.6, 1.1)),
            ("<100", (None, 100.0)),
            ("<=200", (None, 200.0)),
            ("≤ 150", (None, 150.0)),
            (">=60", (60.0, None)),
            ("> 40", (40.0, None)),
            ("≥50", (50.0, None)),
            ("", (None, None)),
            (None, (None, None)),
            ("N/A", (None, None)),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(_parse_ref_range(raw), expected)

    def test_compute_lab_status_boundaries(self):
        # Exact boundaries for normal 3.5-5.1, critical 2.8 / 6.0
        self.assertEqual(_compute_lab_status(3.5, 3.5, 5.1, 2.8, 6.0, None)[0], "normal")
        self.assertEqual(_compute_lab_status(5.1, 3.5, 5.1, 2.8, 6.0, None)[0], "normal")
        self.assertEqual(_compute_lab_status(3.49, 3.5, 5.1, 2.8, 6.0, None)[0], "low")
        self.assertEqual(_compute_lab_status(5.11, 3.5, 5.1, 2.8, 6.0, None)[0], "high")
        self.assertEqual(_compute_lab_status(2.8, 3.5, 5.1, 2.8, 6.0, None)[0], "critical_low")
        self.assertEqual(_compute_lab_status(6.0, 3.5, 5.1, 2.8, 6.0, None)[0], "critical_high")
        # Explicit flag override when ref range is absent
        self.assertEqual(_compute_lab_status(120, None, None, None, None, "H")[0], "high")
        self.assertEqual(_compute_lab_status(12, None, None, None, None, "LOW")[0], "low")
        # Gauge clamping bounds
        for val in (-100, 0, 2.0, 4.2, 10.0, 999):
            _, pct = _compute_lab_status(val, 3.5, 5.1, 2.8, 6.0, None)
            self.assertGreaterEqual(pct, 2.0)
            self.assertLessEqual(pct, 98.0)

    def test_strict_inequality_boundary_at_threshold(self):
        # Value equal to strict "<100" must be flagged HIGH, not normal
        text = "LDL Cholesterol: 100 mg/dL (Ref: <100)"
        labs = extract_labs(text)
        self.assertEqual(len(labs), 1)
        self.assertEqual(labs[0]["status"], "high")

        # Value equal to strict ">60" must be flagged LOW
        text2 = "eGFR: 60 mL/min/1.73m2 (Ref: >60)"
        labs2 = extract_labs(text2)
        self.assertEqual(len(labs2), 1)
        self.assertEqual(labs2[0]["status"], "low")

    def test_extract_labs_formats_and_dedup(self):
        text = """
        Age: 42
        BP: 120/80 mmHg
        Glucose: 112 mg/dL (Ref: 70-99) H; Potassium: 6.2 mmol/L (Ref: 3.5-5.1) H
        Glucose: 99 mg/dL (Ref: 70-99)
        CustomMarker: 4.5 U/L (Ref: 1.0-3.0) H
        """
        labs = extract_labs(text)
        ids = [l["id"] for l in labs]
        self.assertIn("glucose", ids)
        self.assertIn("potassium", ids)
        self.assertIn("custommarker", ids)
        self.assertEqual(ids.count("glucose"), 1, "Duplicate labs must be deduplicated")
        self.assertNotIn("age", ids)
        self.assertNotIn("bp", ids)

    def test_jargon_matching_no_overlaps_and_no_false_substrings(self):
        # Substrings inside larger English words must NOT match 2-letter abbreviations
        tricky = "The post-visit document shows modest improvement and no drama."
        matches = find_jargon_matches(tricky)
        matched_words = [m["matched_text"].lower() for m in matches]
        self.assertNotIn("po", matched_words)
        self.assertNotIn("dm", matched_words)

        # Longest phrase wins over shorter nested terms
        nested = "Minimal bilateral pleural effusions noted."
        n_matches = find_jargon_matches(nested)
        self.assertEqual(len(n_matches), 1)
        self.assertEqual(n_matches[0]["term"], "minimal bilateral pleural effusions")

        # Verify no overlaps across all sample reports
        for sample in SAMPLE_REPORTS:
            ms = find_jargon_matches(sample["text"])
            for i in range(len(ms) - 1):
                self.assertLessEqual(
                    ms[i]["end"],
                    ms[i + 1]["start"],
                    f"Overlapping highlights in {sample['id']}: {ms[i]} vs {ms[i+1]}",
                )

    def test_flesch_kincaid_grade_bounds(self):
        self.assertEqual(flesch_kincaid_grade(""), 0.0)
        self.assertEqual(flesch_kincaid_grade("   "), 0.0)
        simple = "The cat sat on the mat. It is a good day. You are fine."
        complex_med = (
            "Transaminitis secondary to hepatic steatosis with concurrent hyperlipidemia "
            "and mild bibasilar atelectasis necessitates comprehensive clinical correlation."
        )
        g_simple = flesch_kincaid_grade(simple)
        g_complex = flesch_kincaid_grade(complex_med)
        self.assertGreaterEqual(g_simple, 1.0)
        self.assertLessEqual(g_complex, 18.0)
        self.assertGreater(g_complex, g_simple)

    def test_upload_extractors_all_types(self):
        # UTF-8 txt
        t, w = extract_text_from_upload("lab.txt", "Glucose: 90 mg/dL".encode("utf-8"))
        self.assertIn("Glucose", t)
        self.assertIsNone(w)

        # Latin-1 txt fallback
        t_lat, w_lat = extract_text_from_upload("lab.txt", "Result: 95 µg/dL".encode("latin-1"))
        self.assertIn("95", t_lat)
        self.assertIsNotNone(w_lat)

        # Valid JSON
        t_json, w_json = extract_text_from_upload("r.json", json.dumps({"glucose": 95}).encode("utf-8"))
        self.assertIn("glucose", t_json)
        self.assertIsNone(w_json)

        # Invalid JSON fallback
        t_bad, w_bad = extract_text_from_upload("r.json", b"{not valid json")
        self.assertIn("not valid", t_bad)
        self.assertIsNotNone(w_bad)

        # Synthetic FlateDecode PDF containing Tj stream
        pdf_stream = zlib.compress(b"BT (Glucose: 112 mg/dL fasting blood test result) Tj ET")
        fake_pdf = b"%PDF-1.4\n1 0 obj\n<< /Length 50 >>\nstream\n" + pdf_stream + b"\nendstream\nendobj\n%%EOF"
        t_pdf, w_pdf = extract_text_from_upload("report.pdf", fake_pdf)
        self.assertIn("Glucose: 112", t_pdf)

        # Scanned/empty PDF gives friendly warning
        empty_pdf = b"%PDF-1.4\n%%EOF"
        t_epdf, w_epdf = extract_text_from_upload("scan.pdf", empty_pdf)
        self.assertEqual(t_epdf, "")
        self.assertIn("scanned", w_epdf.lower())


class TestDifferentialAndMetamorphic(unittest.TestCase):
    """Differential testing: compare outputs across conditions, levels, and interfaces."""

    def test_every_urgent_term_affirmed_vs_negated_diff(self):
        for phrase, _ in URGENT_TERMS:
            with self.subTest(phrase=phrase):
                affirmed = f"Impression: Findings indicate {phrase}."
                negated_before = f"Impression: No evidence of {phrase} is seen."
                negated_after = f"Impression: {phrase} ruled out on testing."
                safety_instr = f"Discharge note: Return immediately for {phrase}."

                rf_affirmed = detect_red_flags(affirmed, [])
                rf_neg_pre = detect_red_flags(negated_before, [])
                rf_neg_post = detect_red_flags(negated_after, [])
                rf_instr = detect_red_flags(safety_instr, [])

                self.assertTrue(rf_affirmed, f"Affirmed '{phrase}' MUST trigger red flag")
                self.assertEqual(rf_neg_pre, [], f"Negated prefix '{phrase}' MUST NOT trigger red flag")
                self.assertEqual(rf_neg_post, [], f"Negated suffix '{phrase}' MUST NOT trigger red flag")
                self.assertEqual(rf_instr, [], f"Discharge warning '{phrase}' MUST NOT trigger red flag")

    def test_reading_level_diff_invariants(self):
        for sample in SAMPLE_REPORTS:
            res_simple = parse_and_translate_report(sample["text"], reading_level="simple")
            res_std = parse_and_translate_report(sample["text"], reading_level="standard")
            res_det = parse_and_translate_report(sample["text"], reading_level="detailed")

            # Core extracted counts must stay invariant across explanation levels
            self.assertEqual(res_simple["stats"]["total_labs"], res_std["stats"]["total_labs"])
            self.assertEqual(res_simple["stats"]["total_labs"], res_det["stats"]["total_labs"])
            self.assertEqual(res_simple["stats"]["terms_translated"], res_det["stats"]["terms_translated"])
            self.assertEqual(res_simple["urgency"], res_det["urgency"])

            # Differential: 'detailed' preserves original terms in parentheses
            joined_simple = "\n".join(s["translated"] for s in res_simple["sections"])
            joined_det = "\n".join(s["translated"] for s in res_det["sections"])
            self.assertNotEqual(joined_simple, joined_det, f"Expected simple vs detailed diff in {sample['id']}")
            self.assertIn("(", joined_det)

    def test_idempotency_determinism(self):
        text = SAMPLE_REPORTS[0]["text"]
        r1 = parse_and_translate_report(text, reading_level="standard")
        r2 = parse_and_translate_report(text, reading_level="standard")
        self.assertEqual(r1, r2)

    def test_direct_vs_http_api_parity(self):
        client = app.test_client()
        for sample in SAMPLE_REPORTS:
            direct = parse_and_translate_report(sample["text"], reading_level="simple")
            resp = client.post("/api/translate", json={"text": sample["text"], "reading_level": "simple"})
            self.assertEqual(resp.status_code, 200)
            via_http = resp.get_json()
            self.assertEqual(direct["stats"], via_http["stats"])
            self.assertEqual(direct["urgency"], via_http["urgency"])
            self.assertEqual(len(direct["labs"]), len(via_http["labs"]))
            self.assertEqual(len(direct["glossary_hits"]), len(via_http["glossary_hits"]))

    def test_invalid_reading_level_falls_back_to_simple(self):
        r = parse_and_translate_report(SAMPLE_REPORTS[0]["text"], reading_level="phd-level")
        self.assertEqual(r["reading_level"], "simple")


class TestChatbotAndAPIErrors(unittest.TestCase):
    """Test chatbot fallback, LLM error resilience, API validation, and security."""

    def test_chatbot_all_intents_and_tfidf_fallback(self):
        report = parse_and_translate_report(SAMPLE_REPORTS[3]["text"])  # ED discharge
        # Exact medication inquiry
        r_med = answer_question("Explain my medications and PRN dose", report)
        self.assertIn("omeprazole", r_med["answer"].lower())
        # Section lookup
        r_sec = answer_question("Explain the discharge instructions", report)
        self.assertIn("follow up", r_sec["answer"].lower())
        # General reassuring inquiry
        r_ok = answer_question("What looks normal and reassuring?", report)
        self.assertTrue(r_ok["answer"])
        # Non-matching gibberish -> graceful fallback (no crash, no hallucination)
        r_gib = answer_question("zxqwerty plmokn unknownphrase", report)
        self.assertIn("didn't find an exact match", r_gib["answer"].lower())
        # Invalid external LLM config gracefully falls back to local engine
        r_llm = answer_question(
            "Summarize my report",
            report,
            llm_config={"provider": "openai", "api_key": "", "model": "gpt-4o-mini"},
        )
        self.assertEqual(r_llm["engine"], "local")
        self.assertTrue(r_llm["answer"])

    def test_api_error_conditions(self):
        client = app.test_client()
        # Malformed JSON / missing fields
        self.assertEqual(client.post("/api/translate", data="not json", content_type="application/json").status_code, 400)
        self.assertEqual(client.post("/api/translate", json={}).status_code, 400)
        self.assertEqual(client.post("/api/upload", data={}).status_code, 400)
        self.assertEqual(
            client.post("/api/upload", data={"file": (io.BytesIO(b"hi"), "")}, content_type="multipart/form-data").status_code,
            400,
        )
        # Empty scanned PDF upload returns 400 with helpful error
        r_pdf = client.post(
            "/api/upload",
            data={"file": (io.BytesIO(b"%PDF-1.4\n%%EOF"), "scan.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r_pdf.status_code, 400)
        self.assertIn("scanned", r_pdf.get_json()["error"].lower())

        # Over 5 MB upload rejected with 413
        big = io.BytesIO(b"a" * (5 * 1024 * 1024 + 1024))
        r_big = client.post(
            "/api/upload",
            data={"file": (big, "huge.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r_big.status_code, 413)

        # Chat empty question
        sample_report = parse_and_translate_report(SAMPLE_REPORTS[0]["text"])
        self.assertEqual(client.post("/api/chat", json={"question": "   ", "report": sample_report}).status_code, 400)

        # Unknown SPA route falls back cleanly to index.html; unknown API route returns JSON 404
        spa = client.get("/some/unknown/route")
        self.assertEqual(spa.status_code, 200)
        self.assertIn(b"ClearChart", spa.data)
        api_404 = client.get("/api/does-not-exist")
        self.assertEqual(api_404.status_code, 404)
        self.assertIn("error", api_404.get_json())

    def test_xss_payload_safety_static_and_backend(self):
        payload = 'Findings: <script>alert(1)</script> Mild cardiomegaly <img src=x onerror="alert(2)">'
        r = parse_and_translate_report(payload)
        self.assertTrue(any(h["term"] == "mild cardiomegaly" for h in r["glossary_hits"]))

        # Verify frontend uses escapeHtml before inserting dynamic report data into innerHTML
        app_js = (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function escapeHtml(", app_js)
        self.assertNotIn("innerHTML = r.overview", app_js)
        self.assertNotIn("innerHTML = content", app_js)
        # Ensure original report text highlighting escapes every slice
        self.assertIn("escapeHtml(original.slice(", app_js)
        self.assertIn("escapeHtml(sec.translated)", app_js)
        # Ensure no raw eval or Function constructor
        self.assertIsNone(re.search(r"\beval\s*\(|new\s+Function\s*\(", app_js))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
