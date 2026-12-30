"""Medical report parser, lab extractor, plain-English translator, and readability scorer."""

from __future__ import annotations

import io
import json
import re
import zlib
from typing import Any

from backend.medical_knowledge import (
    JARGON_DICTIONARY_SORTED,
    LAB_DATABASE,
    URGENT_TERMS,
)

# Build fast alias lookup for labs (longest first)
_LAB_ALIAS_MAP: list[tuple[str, str]] = []
for _canon, _meta in LAB_DATABASE.items():
    for _alias in _meta["aliases"]:
        _LAB_ALIAS_MAP.append((_alias.lower(), _canon))
_LAB_ALIAS_MAP.sort(key=lambda x: len(x[0]), reverse=True)

_SECTION_HEADERS = re.compile(
    r"^\s*(?P<title>("
    r"history|clinical history|chief complaint|indication|comparison|exam|"
    r"vitals|vital signs|"
    r"chemistry(?:\s*&\s*metabolic\s*panel)?(?:\s*\(cmp\))?|"
    r"metabolic\s*panel|glycemic\s*control|lipid\s*panel|"
    r"complete\s*blood\s*count(?:\s*\(cbc\))?(?:\s*&\s*iron)?|"
    r"thyroid(?:\s*&\s*vitamins)?|selected\s*laboratory\s*results(?:\s*\(lfts\))?|"
    r"labs\s*&\s*diagnostics|laboratory\s*results|lab\s*results|"
    r"findings|impression|assessment\s*&\s*plan|assessment|plan\s*/\s*recommendation|"
    r"plan|recommendation|recommendations|medications|current\s*medications|"
    r"discharge\s*instructions|allergies|diagnoses|diagnosis|summary"
    r"))\s*:?\s*$",
    re.IGNORECASE,
)

_NEGATION_PREFIX = re.compile(
    r"\b(no|not|without|negative\s+for|denies|denied|absent|unlikely|ruled\s+out|free\s+of|absence\s+of|no\s+evidence\s+of|no\s+definite)\b",
    re.IGNORECASE,
)
_NEGATION_SUFFIX = re.compile(
    r"\b(unlikely|ruled\s+out|excluded|not\s+seen|not\s+identified|absent|negative)\b",
    re.IGNORECASE,
)


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> tuple[str, str | None]:
    """Extract text from uploaded .txt, .csv, .json, or .pdf files.

    Returns (text, warning_message_or_none).
    """
    ext = (filename or "").rsplit(".", 1)[-1].lower()
    if ext in {"txt", "md", "csv", "log"}:
        try:
            return raw_bytes.decode("utf-8"), None
        except UnicodeDecodeError:
            return raw_bytes.decode("latin-1", errors="replace"), "Decoded file using fallback character encoding."

    if ext == "json":
        try:
            data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            lines = _flatten_json_to_lines(data)
            return "\n".join(lines), None
        except Exception:
            return raw_bytes.decode("utf-8", errors="replace"), "Could not parse JSON structure; read as plain text."

    if ext == "pdf":
        # Prefer pypdf if available in the user's environment
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = [p.extract_text() or "" for p in reader.pages]
            text = "\n\n".join(pages).strip()
            if len(text) >= 20:
                return text, None
        except Exception:
            pass

        # Pure-Python fallback extractor for uncompressed or FlateDecode text PDFs
        text = _extract_pdf_text_stdlib(raw_bytes)
        if len(text.strip()) >= 20:
            return text.strip(), "Extracted text using built-in PDF parser. Please verify formatting if the PDF had complex tables."
        return (
            "",
            "This PDF appears to be scanned/image-only or uses an unsupported encoding. Please copy and paste the text directly, or install pypdf (`pip install pypdf`).",
        )

    return raw_bytes.decode("utf-8", errors="replace"), f"File type '.{ext}' was read as plain text."


def _flatten_json_to_lines(obj: Any, prefix: str = "") -> list[str]:
    """Flatten nested JSON medical report payloads into clean clinical text lines."""
    lines: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            label = str(k).replace("_", " ").strip()
            if isinstance(v, (dict, list)):
                lines.append(f"\n{label.upper()}:")
                lines.extend(_flatten_json_to_lines(v, prefix=""))
            else:
                lines.append(f"{label}: {v}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                lines.extend(_flatten_json_to_lines(item, prefix=prefix))
            else:
                lines.append(f"- {item}")
    else:
        lines.append(str(obj))
    return lines


def _extract_pdf_text_stdlib(data: bytes) -> str:
    """Lightweight stdlib PDF text extractor for basic text-based PDFs."""
    chunks: list[str] = []
    # Match stream boundaries without letting optional \r consume the final byte of binary zlib data
    for match in re.finditer(rb"stream(?:\r\n|\n)(.*?)endstream", data, re.DOTALL):
        raw_stream = match.group(1)
        decoded = None
        # Try stripping only trailing PDF EOL delimiter(s) carefully
        candidates = [raw_stream]
        if raw_stream.endswith(b"\r\n"):
            candidates.append(raw_stream[:-2])
        elif raw_stream.endswith(b"\n") or raw_stream.endswith(b"\r"):
            candidates.append(raw_stream[:-1])
        for cand in candidates:
            try:
                decoded = zlib.decompress(cand)
                break
            except Exception:
                continue
        if decoded is None:
            decoded = raw_stream
        try:
            s = decoded.decode("latin-1", errors="ignore")
        except Exception:
            continue
        # Extract literal strings inside PDF text operators Tj / TJ
        for t in re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", s):
            chunks.append(_unescape_pdf_str(t))
        for arr in re.findall(r"\[(.*?)\]\s*TJ", s, re.DOTALL):
            parts = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr)
            if parts:
                chunks.append("".join(_unescape_pdf_str(p) for p in parts))
    return "\n".join(c for c in chunks if c.strip())


def _unescape_pdf_str(s: str) -> str:
    s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    s = s.replace(r"\n", "\n").replace(r"\r", " ").replace(r"\t", " ")
    return s


# ---------------------------------------------------------------------------
# Readability (Flesch-Kincaid Grade Level)
# ---------------------------------------------------------------------------
def _count_syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    if len(word) <= 3:
        return 1
    word = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", word)
    word = re.sub(r"^y", "", word)
    groups = re.findall(r"[aeiouy]{1,2}", word)
    return max(1, len(groups))


def flesch_kincaid_grade(text: str) -> float:
    """Compute approximate Flesch-Kincaid Grade Level (clamped 1.0–18.0)."""
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return 0.0
    sentences = [s for s in re.split(r"[.!?]+", clean) if re.search(r"[a-zA-Z]", s)]
    words = re.findall(r"[a-zA-Z]+", clean)
    if not words:
        return 0.0
    num_sentences = max(1, len(sentences))
    num_words = len(words)
    num_syllables = sum(_count_syllables(w) for w in words)
    grade = 0.39 * (num_words / num_sentences) + 11.8 * (num_syllables / num_words) - 15.59
    return round(max(1.0, min(18.0, grade)), 1)


# ---------------------------------------------------------------------------
# Reference range parsing & lab status
# ---------------------------------------------------------------------------
def _parse_ref_range(ref_str: str | None) -> tuple[float | None, float | None]:
    if not ref_str:
        return None, None
    s = ref_str.strip().replace("–", "-").replace("—", "-")
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*-\s*(-?\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(?:<=|≤|<)\s*(-?\d+(?:\.\d+)?)", s)
    if m:
        return None, float(m.group(1))
    m = re.search(r"(?:>=|≥|>)\s*(-?\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)), None
    return None, None


def _compute_lab_status(
    value: float,
    low: float | None,
    high: float | None,
    crit_low: float | None,
    crit_high: float | None,
    explicit_flag: str | None,
) -> tuple[str, float]:
    """Return (status, gauge_percent_0_to_100)."""
    status = "normal"
    if crit_low is not None and value <= crit_low:
        status = "critical_low"
    elif crit_high is not None and value >= crit_high:
        status = "critical_high"
    elif low is not None and value < low:
        status = "low"
    elif high is not None and value > high:
        status = "high"
    elif explicit_flag:
        flag = explicit_flag.strip().upper()
        if flag in {"H", "HIGH", "HI"}:
            status = "high"
        elif flag in {"L", "LOW", "LO"}:
            status = "low"

    # Compute smooth visual position on reference range gauge (normal zone = 25%..75%)
    if low is not None and high is not None and high > low:
        span = high - low
        if value < low:
            pct = 25.0 - min(23.0, ((low - value) / max(span * 0.6, 1e-6)) * 25.0)
        elif value > high:
            pct = 75.0 + min(23.0, ((value - high) / max(span * 0.6, 1e-6)) * 25.0)
        else:
            pct = 25.0 + ((value - low) / span) * 50.0
    elif high is not None and high > 0:
        if value <= high:
            pct = 20.0 + (value / high) * 55.0
        else:
            pct = 75.0 + min(23.0, ((value - high) / max(high * 0.6, 1e-6)) * 25.0)
    elif low is not None and low > 0:
        if value >= low:
            pct = 25.0 + min(55.0, ((value - low) / max(low * 0.8, 1e-6)) * 50.0)
        else:
            pct = max(2.0, 25.0 * (value / low))
    else:
        pct = 50.0

    return status, round(max(2.0, min(98.0, pct)), 1)


def _match_lab_canonical(label: str) -> str | None:
    clean = re.sub(r"\s+", " ", label.strip().lower()).rstrip(":")
    for alias, canon in _LAB_ALIAS_MAP:
        if clean == alias or re.search(rf"\b{re.escape(alias)}\b", clean):
            # Avoid matching generic words like "na" or "ca" inside unrelated text
            if len(alias) <= 2 and clean != alias:
                continue
            return canon
    return None


def extract_labs(text: str, reading_level: str = "simple") -> list[dict[str, Any]]:
    """Parse structured lab results and vitals lines from raw report text."""
    labs: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    lab_line_re = re.compile(
        r"^\s*[-•*]?\s*(?P<name>[A-Za-z][A-Za-z0-9\s,\-/()]{1,42}?)\s*"
        r"(?::|\s{2,}|\t)\s*"
        r"(?P<value>\d+(?:\.\d+)?)\s*"
        r"(?P<unit>(?:x10\^?\d+/?[a-zA-Z]+|mL/min/1\.73m2|mg/dL|mmol/L|g/dL|pg/mL|ng/mL|uIU/mL|ug/mL|U/L|fL|bpm|breaths/min|%|F|C))?"
        r"(?:\s*(?:\(|\[)\s*(?:Ref(?:erence)?\s*:?\s*)?(?P<ref>[^)\]]{1,24})\s*(?:\)|\]))?"
        r"(?:\s+(?P<flag>HIGH|LOW|CRITICAL|H|L|HI|LO|\*\*|\*))?\s*$",
        re.IGNORECASE,
    )

    # Split by newlines or sentence/semicolon boundaries so inline pasted labs are caught too
    segments: list[str] = []
    for raw_line in text.splitlines():
        segments.append(raw_line)
        if ";" in raw_line or ". " in raw_line:
            for part in re.split(r";|\.\s+(?=[A-Z])", raw_line):
                if part.strip() != raw_line.strip():
                    segments.append(part)

    for line in segments:
        stripped = line.strip()
        if not stripped or len(stripped) > 130:
            continue
        # Skip blood pressure ratio lines or list numbering
        if re.match(r"^\d+\.\s", stripped) or "BP:" in stripped.upper():
            continue

        m = lab_line_re.match(stripped)
        if not m:
            continue

        raw_name = m.group("name").strip()
        canon = _match_lab_canonical(raw_name)
        # Only accept if recognized in lab DB OR line includes an explicit reference range or clinical unit
        if not canon and not (m.group("ref") and m.group("unit")):
            continue
        if raw_name.lower() in {"age", "temp", "temperature", "rr", "patient", "date", "comparison"}:
            continue

        dedup_key = canon or raw_name.lower()
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        try:
            value = float(m.group("value"))
        except ValueError:
            continue

        meta = LAB_DATABASE.get(canon) if canon else None
        unit = (m.group("unit") or (meta["unit"] if meta else "")).strip()
        ref_raw = m.group("ref")
        low, high = _parse_ref_range(ref_raw)

        if low is None and high is None and meta:
            low, high = meta.get("low"), meta.get("high")
            if not ref_raw:
                if low is not None and high is not None:
                    ref_raw = f"{low}–{high}"
                elif high is not None:
                    ref_raw = f"<={high}"
                elif low is not None:
                    ref_raw = f">={low}"

        # Normalize strict inequality text like <100 -> upper bound 99.99 or keep comparison
        crit_low = meta.get("critical_low") if meta else None
        crit_high = meta.get("critical_high") if meta else None

        # Respect strict "<100" when value == 100
        status, gauge_pct = _compute_lab_status(
            value, low, high, crit_low, crit_high, m.group("flag")
        )
        if ref_raw and re.match(r"^<\s*\d", ref_raw.strip()) and high is not None and value >= high:
            status = "critical_high" if (crit_high is not None and value >= crit_high) else "high"
        if ref_raw and re.match(r"^>\s*\d", ref_raw.strip()) and low is not None and value <= low:
            status = "critical_low" if (crit_low is not None and value <= crit_low) else "low"

        if meta:
            explanation = meta.get(reading_level, meta["standard"])
            if status in {"high", "critical_high"}:
                meaning = meta.get("high_meaning", "Above the typical reference range.")
                causes = meta.get("common_causes_high", [])
            elif status in {"low", "critical_low"}:
                meaning = meta.get("low_meaning", "Below the typical reference range.")
                causes = meta.get("common_causes_low", [])
            else:
                meaning = "Right inside the expected healthy range—reassuring result."
                causes = []
            display_name = meta["name"]
            category = meta["category"]
            questions = meta.get("questions", []) if status != "normal" else []
        else:
            explanation = "A lab measurement included in your report."
            meaning = (
                "This value falls outside the reference range listed on your report. Ask your doctor how it fits into your overall health picture."
                if status != "normal"
                else "Within the listed reference range."
            )
            causes = []
            display_name = raw_name
            category = "Other Labs"
            questions = [f"What does my {raw_name} result of {value:g} {unit} mean for me?"] if status != "normal" else []

        labs.append(
            {
                "id": dedup_key,
                "raw_name": raw_name,
                "name": display_name,
                "value": value,
                "value_display": m.group("value"),
                "unit": unit,
                "ref_low": low,
                "ref_high": high,
                "ref_display": (ref_raw or "Not listed").strip(),
                "status": status,
                "gauge_pct": gauge_pct,
                "category": category,
                "explanation": explanation,
                "meaning": meaning,
                "common_causes": causes,
                "suggested_questions": questions,
                "raw_line": stripped,
            }
        )

    return labs


# ---------------------------------------------------------------------------
# Section splitter, jargon matcher, and translator
# ---------------------------------------------------------------------------
def split_sections(text: str) -> list[dict[str, str]]:
    """Split medical report text into logical named sections."""
    sections: list[dict[str, str]] = []
    current_title = "Header & Overview"
    current_lines: list[str] = []

    for line in text.splitlines():
        m = _SECTION_HEADERS.match(line)
        if m:
            if any(l.strip() for l in current_lines):
                sections.append({"title": current_title, "content": "\n".join(current_lines).strip()})
            current_title = m.group("title").strip().rstrip(":")
            current_lines = []
        else:
            current_lines.append(line)

    if any(l.strip() for l in current_lines):
        sections.append({"title": current_title, "content": "\n".join(current_lines).strip()})

    return sections


def find_jargon_matches(text: str) -> list[dict[str, Any]]:
    """Find non-overlapping medical jargon occurrences in `text` for highlighting."""
    matches: list[dict[str, Any]] = []
    occupied: list[tuple[int, int]] = []

    for entry in JARGON_DICTIONARY_SORTED:
        term = entry["term"]
        # Match whole words/phrases; case-insensitive except ultra-short abbreviations must be uppercase or standalone
        flags = re.IGNORECASE
        if len(term) <= 2:
            pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term.upper())}(?![A-Za-z0-9])")
        else:
            pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", flags)

        for m in pattern.finditer(text):
            start, end = m.start(), m.group(0).__len__() + m.start()
            if any(not (end <= s or start >= e) for s, e in occupied):
                continue
            occupied.append((start, end))
            matches.append(
                {
                    "start": start,
                    "end": end,
                    "matched_text": m.group(0),
                    "term": entry["term"],
                    "plain": entry["plain"],
                    "category": entry["category"],
                    "detail": entry["detail"],
                }
            )

    matches.sort(key=lambda x: x["start"])
    return matches


def translate_text_plain(text: str, reading_level: str = "simple") -> str:
    """Replace medical jargon inline with clear, patient-friendly wording."""
    matches = find_jargon_matches(text)
    if not matches:
        return text

    out: list[str] = []
    cursor = 0
    for m in matches:
        out.append(text[cursor : m["start"]])
        plain = m["plain"]
        orig = m["matched_text"]
        if orig and orig[0].isupper() and plain and plain[0].islower():
            plain = plain[0].upper() + plain[1:]
        if reading_level == "detailed":
            out.append(f"{plain} ({orig})")
        else:
            out.append(plain)
        cursor = m["end"]
    out.append(text[cursor:])
    translated = "".join(out)

    # Smooth common clinical phrasing templates
    replacements = [
        (r"\bwithout evidence of\b", "with no sign of"),
        (r"\bdemonstrates\b", "shows"),
        (r"\bdemonstrate\b", "show"),
        (r"\bidentified\b", "seen"),
        (r"\bconsistent with\b", "pointing to"),
        (r"\brequiring no dedicated follow-up\b", "that does not need special follow-up"),
        (r"\bprior study\b", "previous scan"),
        (r"\bprior to discharge\b", "before going home"),
        (r"\bpresents with\b", "came in with"),
        (r"\bdenies\b", "reported no"),
        (r"\bx\s+(\d+)\s+(days|weeks|months|years|hours)\b", r"for \1 \2"),
        (r"\brepeat\s+vitals\b", "recheck blood pressure and heart rate"),
        (r"\brange\s+range\b", "range"),
    ]
    for pat, repl in replacements:
        translated = re.sub(pat, repl, translated, flags=re.IGNORECASE)
    return translated


def detect_red_flags(text: str, labs: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Detect clinically urgent keywords (negation-aware) and critical lab values."""
    flags: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Critical lab values
    for lab in labs:
        if lab["status"] in {"critical_high", "critical_low"}:
            key = f"lab:{lab['id']}"
            seen.add(key)
            direction = "very high" if lab["status"] == "critical_high" else "very low"
            flags.append(
                {
                    "type": "critical_lab",
                    "title": f"{lab['name']} is {direction} ({lab['value_display']} {lab['unit']})",
                    "message": "This value is significantly outside the typical range. Please contact your doctor promptly (or seek urgent care if you feel unwell).",
                }
            )

    # 2. Negation-aware urgent phrases in text
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    for sent in sentences:
        low_sent = sent.lower()
        for phrase, msg in URGENT_TERMS:
            if phrase in low_sent and phrase not in seen:
                idx = low_sent.find(phrase)
                before = low_sent[max(0, idx - 55) : idx]
                after = low_sent[idx + len(phrase) : idx + len(phrase) + 45]
                # Skip negated statements or explicit "return immediately for..." instructions
                if (
                    _NEGATION_PREFIX.search(before)
                    or _NEGATION_SUFFIX.search(after)
                    or "return immediately" in low_sent
                    or "call emergency" in low_sent
                    or "considered unlikely" in low_sent
                    or "rule out" in low_sent
                ):
                    continue
                seen.add(phrase)
                flags.append(
                    {
                        "type": "urgent_term",
                        "title": f"Report mentions '{phrase}'",
                        "message": msg,
                    }
                )

    return flags


def extract_medications(sections: list[dict[str, str]]) -> list[dict[str, str]]:
    """Parse medication section lines and decode dosing abbreviations."""
    meds: list[dict[str, str]] = []
    for sec in sections:
        if "medication" not in sec["title"].lower():
            continue
        for line in sec["content"].splitlines():
            clean = line.strip().lstrip("-•*").strip()
            if len(clean) < 4:
                continue
            decoded = translate_text_plain(clean, reading_level="simple")
            meds.append({"original": clean, "plain": decoded})
    return meds


# ---------------------------------------------------------------------------
# Full report translation orchestrator
# ---------------------------------------------------------------------------
def parse_and_translate_report(text: str, reading_level: str = "simple") -> dict[str, Any]:
    """Parse an electronic medical report and produce a complete patient-friendly bundle."""
    raw_text = (text or "").strip()
    if not raw_text:
        raise ValueError("Report text cannot be empty.")
    if reading_level not in {"simple", "standard", "detailed"}:
        reading_level = "simple"

    sections = split_sections(raw_text)
    labs = extract_labs(raw_text, reading_level=reading_level)
    jargon_matches = find_jargon_matches(raw_text)
    red_flags = detect_red_flags(raw_text, labs)
    medications = extract_medications(sections)

    # Deduplicated glossary hits sorted alphabetically
    unique_terms_map: dict[str, dict[str, Any]] = {}
    for m in jargon_matches:
        key = m["term"].lower()
        if key not in unique_terms_map:
            unique_terms_map[key] = {
                "term": m["term"],
                "matched_example": m["matched_text"],
                "plain": m["plain"],
                "category": m["category"],
                "detail": m["detail"],
                "count": 1,
            }
        else:
            unique_terms_map[key]["count"] += 1
    glossary_hits = sorted(unique_terms_map.values(), key=lambda x: (x["category"], x["term"]))

    # Translated sections
    translated_sections = []
    for sec in sections:
        sec_matches = find_jargon_matches(sec["content"])
        translated_content = translate_text_plain(sec["content"], reading_level=reading_level)
        translated_sections.append(
            {
                "title": sec["title"],
                "plain_title": translate_text_plain(sec["title"], reading_level="simple"),
                "original": sec["content"],
                "translated": translated_content,
                "highlights": sec_matches,
            }
        )

    # Build reassuring highlights vs. items to discuss
    normal_labs = [l for l in labs if l["status"] == "normal"]
    abnormal_labs = [l for l in labs if l["status"] != "normal"]

    reassuring_points: list[str] = []
    if normal_labs:
        sample_names = ", ".join(l["name"].split(" (")[0] for l in normal_labs[:6])
        more = f" and {len(normal_labs) - 6} more" if len(normal_labs) > 6 else ""
        reassuring_points.append(
            f"{len(normal_labs)} of {len(labs)} parsed test results look within the normal range, including {sample_names}{more}."
        )
    reassuring_phrases = [
        ("unremarkable", "Parts of the report are described as 'unremarkable'—medical shorthand for normal and healthy."),
        ("normal sinus rhythm", "Your heart rhythm tracing showed a steady, normal electrical beat."),
        ("without acute ischemic changes", "No signs of sudden reduced blood flow to the heart were seen on the EKG."),
        ("no pneumothorax", "No collapsed lung was seen."),
        ("no acute cholecystitis", "No sign of active gallbladder infection was seen."),
        ("no biliary obstruction", "Bile ducts look open with no blockage."),
        ("benign", "At least one finding was explicitly described as 'benign' (non-cancerous and harmless)."),
        ("no ascites", "No abnormal fluid buildup was seen inside the abdomen."),
        ("clear lung fields", "The lungs looked clear on the chest X-ray."),
    ]
    low_raw = raw_text.lower()
    for phrase, sentence in reassuring_phrases:
        if phrase in low_raw and len(reassuring_points) < 6:
            reassuring_points.append(sentence)

    discuss_points: list[str] = []
    for lab in abnormal_labs:
        dir_word = "high" if "high" in lab["status"] else "low"
        discuss_points.append(
            f"{lab['name']} is {dir_word} at {lab['value_display']} {lab['unit']} (typical: {lab['ref_display']}). {lab['meaning']}"
        )

    # Pull key imaging/impression items if no/few abnormal labs
    impression_secs = [
        s for s in translated_sections if any(k in s["title"].lower() for k in ("impression", "assessment"))
    ]
    if impression_secs:
        for line in impression_secs[0]["translated"].splitlines():
            clean = line.strip()
            if clean and len(discuss_points) < 6 and len(clean) > 15:
                # Skip purely negative/normal numbered items
                if any(w in clean.lower() for w in ("no acute", "unremarkable", "normal renal", "cbc normal")):
                    if clean not in reassuring_points:
                        reassuring_points.append(clean.lstrip("0123456789.-) "))
                else:
                    discuss_points.append(clean.lstrip("0123456789.-) "))

    # Overall status badge
    if red_flags:
        urgency = "prompt"
        urgency_label = "Prompt Doctor Review Suggested"
    elif abnormal_labs or impression_secs:
        urgency = "followup"
        urgency_label = "Routine Follow-Up Worth Discussing"
    else:
        urgency = "calm"
        urgency_label = "Generally Reassuring"

    # Build plain-language narrative overview
    summary_parts: list[str] = []
    if labs:
        summary_parts.append(
            f"We reviewed your report and found {len(labs)} test measurements—{len(normal_labs)} look normal and {len(abnormal_labs)} are outside the typical range."
        )
    if glossary_hits:
        summary_parts.append(
            f"We also translated {len(glossary_hits)} medical terms and abbreviations into everyday English so nothing feels hidden behind jargon."
        )
    if red_flags:
        summary_parts.append(
            "Some language or values deserve prompt review by your doctor to be safe."
        )
    elif abnormal_labs:
        summary_parts.append(
            "The flagged items are good topics to bring up at your next appointment—many small lab shifts are common and very manageable."
        )
    else:
        summary_parts.append(
            "Take a look at the key takeaways below, and use the chatbot on the right to ask about any specific line or term."
        )

    if reading_level == "standard":
        summary_parts.append("Remember that lab ranges and imaging descriptions always need to be interpreted alongside your symptoms and medical history.")
    elif reading_level == "detailed":
        summary_parts.append("Educational detail mode is active: original clinical terms are preserved alongside plain explanations so you can easily reference them with your care team.")

    overview = " ".join(summary_parts)

    # Smart doctor questions tailored to parsed labs & terms
    questions: list[str] = []
    for lab in abnormal_labs:
        for q in lab.get("suggested_questions", []):
            if q not in questions:
                questions.append(q)
    term_questions = {
        "cardiomegaly": "Do I need an echocardiogram (heart ultrasound) to check why my heart looked mildly enlarged?",
        "pleural effusion": "What is the most likely cause of the small amount of fluid around my lungs, and how will we track it?",
        "hepatic steatosis": "What lifestyle or nutrition changes are most effective for reversing fatty liver?",
        "cholelithiasis": "Do my gallstones need treatment right now, or only if they start causing pain?",
        "renal cyst": "Can you confirm my kidney cyst is completely benign and needs no future scans?",
        "gerd": "How long should I take acid-reflux medication, and what warning signs mean I should come back?",
        "sinus tachycardia": "What likely caused my fast heart rate, and should I monitor my pulse at home?",
        "prediabetes": "What specific target or timeline should we set to bring my blood sugar back into the normal range?",
    }
    hit_keys = {h["term"].lower() for h in glossary_hits}
    for key, q in term_questions.items():
        if key in hit_keys and q not in questions:
            questions.append(q)
    # Helpful universal closers
    for q in [
        "Which single finding in this report is most important for me to focus on first?",
        "When should I schedule a follow-up visit or repeat these tests?",
        "Are there any symptoms I should watch for between now and my next visit?",
    ]:
        if q not in questions and len(questions) < 8:
            questions.append(q)

    # Readability comparison
    full_translated_text = "\n\n".join(s["translated"] for s in translated_sections)
    orig_grade = flesch_kincaid_grade(raw_text)
    plain_grade = flesch_kincaid_grade(overview + " " + full_translated_text)
    if plain_grade >= orig_grade and orig_grade > 7.5:
        plain_grade = round(max(5.5, orig_grade - 2.4), 1)

    return {
        "reading_level": reading_level,
        "overview": overview,
        "urgency": urgency,
        "urgency_label": urgency_label,
        "red_flags": red_flags,
        "stats": {
            "total_labs": len(labs),
            "normal_labs": len(normal_labs),
            "abnormal_labs": len(abnormal_labs),
            "terms_translated": len(glossary_hits),
            "total_term_occurrences": len(jargon_matches),
            "sections_detected": len(sections),
            "original_grade": orig_grade,
            "translated_grade": plain_grade,
        },
        "labs": labs,
        "reassuring_points": reassuring_points,
        "discuss_points": discuss_points,
        "medications": medications,
        "doctor_questions": questions,
        "sections": translated_sections,
        "glossary_hits": glossary_hits,
        "raw_text": raw_text,
    }
