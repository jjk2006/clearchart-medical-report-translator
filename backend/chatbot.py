"""Context-aware interactive FAQ chatbot grounded strictly in the loaded medical report.

Uses a hybrid local engine (intent routing + exact report lookups + scikit-learn TF-IDF
retrieval over report content and glossary), with optional OpenAI / Ollama / Gemini support.
"""

from __future__ import annotations

import os
import re
from typing import Any

import requests
from backend.medical_knowledge import GENERAL_FAQS, JARGON_DICTIONARY_SORTED, LAB_DATABASE


def _call_optional_llm(
    question: str,
    report_data: dict[str, Any],
    history: list[dict[str, str]],
    llm_config: dict[str, str] | None,
) -> tuple[str | None, str]:
    """Optionally query an external LLM provider if explicitly configured by the user."""
    cfg = llm_config or {}
    provider = (cfg.get("provider") or os.getenv("CLEARCHART_LLM_PROVIDER") or "local").lower().strip()
    api_key = (cfg.get("api_key") or "").strip()
    model = (cfg.get("model") or "").strip()

    if provider == "local" or not provider:
        return None, "local"

    system_prompt = (
        "You are ClearChart, a calm, empathetic patient-friendly medical report translator. "
        "Explain medical reports in simple everyday language grounded ONLY in the provided report. "
        "Never diagnose or prescribe. Encourage discussing decisions with a doctor. "
        "Always highlight urgent warning signs calmly if applicable.\n\n"
        f"PARSED REPORT OVERVIEW:\n{report_data.get('overview', '')}\n\n"
        f"RAW REPORT:\n{report_data.get('raw_text', '')[:5000]}"
    )

    try:
        if provider == "openai":
            key = api_key or os.getenv("OPENAI_API_KEY", "")
            if not key:
                return None, "local"
            msgs = [{"role": "system", "content": system_prompt}]
            for h in history[-6:]:
                msgs.append({"role": h.get("role", "user"), "content": h.get("content", "")})
            msgs.append({"role": "user", "content": question})
            r = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"model": model or "gpt-4o-mini", "messages": msgs, "temperature": 0.3, "max_tokens": 550},
                timeout=20,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip(), f"openai:{model or 'gpt-4o-mini'}"

        if provider == "gemini":
            key = api_key or os.getenv("GEMINI_API_KEY", "")
            if not key:
                return None, "local"
            mdl = model or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={key}"
            r = requests.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": question}]}],
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 550},
                },
                timeout=20,
            )
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip(), f"gemini:{mdl}"

        if provider == "ollama":
            base = (cfg.get("base_url") or os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")
            mdl = model or "llama3.2"
            r = requests.post(
                f"{base}/api/chat",
                json={
                    "model": mdl,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": question},
                    ],
                    "stream": False,
                },
                timeout=25,
            )
            r.raise_for_status()
            return r.json()["message"]["content"].strip(), f"ollama:{mdl}"
    except Exception:
        return None, "local"

    return None, "local"


def _suggest_followups(report_data: dict[str, Any], exclude_q: str = "") -> list[str]:
    suggestions: list[str] = []
    abnormal = [l for l in report_data.get("labs", []) if l["status"] != "normal"]
    glossary = report_data.get("glossary_hits", [])

    if abnormal:
        top = abnormal[0]["name"].split(" (")[0]
        suggestions.append(f"What causes high or low {top}?")
    if len(abnormal) > 1:
        suggestions.append("Which abnormal results matter most?")
    if glossary:
        interesting = [g for g in glossary if g["category"] in {"Imaging", "Condition", "Urgent Term"}]
        if interesting:
            suggestions.append(f"What does {interesting[0]['term']} mean?")
    defaults = [
        "Summarize my report in 3 bullet points",
        "Should I be worried about this report?",
        "What questions should I ask my doctor?",
        "What looks normal and reassuring?",
    ]
    for d in defaults:
        if d.lower() != exclude_q.lower() and d not in suggestions:
            suggestions.append(d)
    return suggestions[:4]


def _local_answer(question: str, report_data: dict[str, Any]) -> tuple[str, list[str]]:
    """Deterministic, report-grounded answer engine with TF-IDF fallback."""
    q_low = question.lower().strip()
    labs: list[dict[str, Any]] = report_data.get("labs", [])
    glossary_hits: list[dict[str, Any]] = report_data.get("glossary_hits", [])
    sections: list[dict[str, Any]] = report_data.get("sections", [])
    meds: list[dict[str, Any]] = report_data.get("medications", [])
    red_flags: list[dict[str, Any]] = report_data.get("red_flags", [])

    citations: list[str] = []
    abnormal = [l for l in labs if l["status"] != "normal"]
    normal = [l for l in labs if l["status"] == "normal"]

    # 1. Urgent / "Should I be worried?" intent
    if any(k in q_low for k in ["worry", "worried", "scary", "serious", "dangerous", "urgent", "emergency", "die", "cancer"]):
        if red_flags:
            lines = ["Some items in this report deserve **prompt review by your doctor**:"]
            for rf in red_flags:
                lines.append(f"- **{rf['title']}** — {rf['message']}")
            lines.append("\nIf you are having concerning symptoms (like chest pain, severe shortness of breath, fainting, or sudden weakness), please seek urgent medical care right away.")
            return "\n".join(lines), [rf["title"] for rf in red_flags[:2]]

        if "cancer" in q_low:
            if "benign" in report_data.get("raw_text", "").lower():
                citations.append("Your report includes the reassuring word 'benign' (non-cancerous).")
            return (
                "I don't see words suggesting cancer or malignancy in this report. "
                + ("In fact, it specifically uses the reassuring term **benign** (non-cancerous)." if citations else "However, only your physician can confirm imaging or lab interpretations in the context of your full history.")
                + "\n\nAsk your doctor at your follow-up if anything needs routine monitoring.",
                citations,
            )

        if abnormal:
            ab_list = ", ".join(f"**{l['name'].split(' (')[0]}** ({l['value_display']} {l['unit']})" for l in abnormal[:4])
            return (
                f"It's completely normal to feel anxious reading medical reports, so take a breath. "
                f"I did **not** detect emergency red-flag alerts in this report. There are **{len(abnormal)}** out-of-range measurements to review calmly with your doctor: {ab_list}.\n\n"
                "Many mild shifts outside reference ranges are common, temporary, or very manageable with simple follow-up steps. "
                "Of course, always seek prompt care if you experience new or worsening symptoms.",
                [l["raw_line"] for l in abnormal[:2]],
            )

        return (
            "Good news—I did **not** find urgent red-flag terms or out-of-range lab numbers in this report. "
            "Still, always check in with your doctor if you have ongoing symptoms or questions about how the findings fit your health.",
            ["No urgent red flags or abnormal lab ranges detected."],
        )

    # 2. Summary intent
    if any(k in q_low for k in ["summarize", "summary", "tldr", "tl;dr", "bullet", "bottom line", "overview"]):
        bullets = [f"- **Overview:** {report_data.get('overview', '')}"]
        if abnormal:
            names = ", ".join(f"{l['name'].split(' (')[0]} ({l['status'].replace('_', ' ')})" for l in abnormal[:4])
            bullets.append(f"- **Items to discuss:** {names}.")
        elif report_data.get("discuss_points"):
            bullets.append(f"- **Key takeaway:** {report_data['discuss_points'][0]}")
        if report_data.get("reassuring_points"):
            bullets.append(f"- **Reassuring news:** {report_data['reassuring_points'][0]}")
        return "Here is your report in simple bullet points:\n\n" + "\n".join(bullets), [s["title"] for s in sections[:2]]

    # 3. Normal / reassuring intent
    if any(k in q_low for k in ["normal", "good news", "reassuring", "fine", "healthy", "okay", "ok "]):
        pts = report_data.get("reassuring_points", [])
        if pts:
            return "Here is what looks **reassuring** in your report:\n\n" + "\n".join(f"- {p}" for p in pts), [f"{len(normal)} normal labs"] if normal else []
        return "Your report doesn't list structured normal labs, so ask your doctor to walk through which areas looked healthy and stable.", []

    # 4. Abnormal labs intent
    if any(k in q_low for k in ["abnormal", "out of range", "flagged", "high labs", "low labs", "which results", "matter most"]):
        if not abnormal:
            return (
                "No lab values in this report were flagged outside the typical reference range. "
                "If this is an imaging or narrative report, try asking *'What does the impression mean?'*",
                [],
            )
        lines = [f"There are **{len(abnormal)}** results outside the typical range in your report:\n"]
        for l in abnormal:
            label = l["status"].replace("_", " ").title()
            lines.append(f"- **{l['name']}** — **{l['value_display']} {l['unit']}** ({label}; typical: {l['ref_display']}). {l['meaning']}")
            citations.append(l["raw_line"])
        return "\n".join(lines), citations[:3]

    # 5. Doctor questions intent
    if any(k in q_low for k in ["question", "ask my doctor", "prepare", "appointment", "next step"]):
        qs = report_data.get("doctor_questions", [])
        if qs:
            return "Here are helpful questions tailored to your report to bring to your appointment:\n\n" + "\n".join(f"{i+1}. {q}" for i, q in enumerate(qs[:6])), []

    # 6. Medications intent
    if any(k in q_low for k in ["medication", "medicine", "meds", "pill", "dose", "prescription", "rx", "omeprazole", "lisinopril", "prn", "bid", "qd"]):
        if meds:
            lines = ["Here are the **medications** listed in your report, translated into plain English:\n"]
            for m in meds:
                lines.append(f"- **{m['plain']}**  \n  *Original:* `{m['original']}`")
                citations.append(m["original"])
            lines.append("\nAlways confirm exact dosing and how long to continue each medicine with your doctor or pharmacist.")
            return "\n".join(lines), citations[:3]
        # Fall through if asking about a specific medication term in the glossary

    # 7. Exact lab test lookup (e.g., "What is my LDL?" / "Tell me about HbA1c")
    matched_lab = None
    best_len = 0
    for l in labs:
        meta_aliases = [l["raw_name"].lower(), l["name"].lower(), l["id"].lower()]
        for canon, meta in LAB_DATABASE.items():
            if canon == l["id"]:
                meta_aliases.extend(a.lower() for a in meta["aliases"])
        for alias in meta_aliases:
            if len(alias) >= 2 and re.search(rf"\b{re.escape(alias)}\b", q_low) and len(alias) > best_len:
                matched_lab = l
                best_len = len(alias)
    if matched_lab:
        status_txt = {
            "normal": "within the normal range (reassuring)",
            "high": "above the typical range",
            "low": "below the typical range",
            "critical_high": "significantly above the typical range",
            "critical_low": "significantly below the typical range",
        }.get(matched_lab["status"], matched_lab["status"])
        resp = [
            f"**{matched_lab['name']}**: Your value is **{matched_lab['value_display']} {matched_lab['unit']}** (typical: {matched_lab['ref_display']}) — that is **{status_txt}**.",
            f"\n**What it measures:** {matched_lab['explanation']}",
            f"\n**What your result means:** {matched_lab['meaning']}",
        ]
        if matched_lab.get("common_causes"):
            resp.append("\n**Common reasons this can happen:** " + ", ".join(matched_lab["common_causes"]) + ".")
        if matched_lab.get("suggested_questions"):
            resp.append(f"\n**Good question for your doctor:** *{matched_lab['suggested_questions'][0]}*")
        return "\n".join(resp), [matched_lab["raw_line"]]

    # 8. Exact jargon dictionary term lookup (works even for terms NOT in the report!)
    matched_term = None
    for entry in JARGON_DICTIONARY_SORTED:
        term = entry["term"].lower()
        if len(term) >= 2 and re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", q_low):
            matched_term = entry
            break
    if matched_term:
        in_report = any(g["term"].lower() == matched_term["term"].lower() for g in glossary_hits)
        presence = "This term **appears in your report**." if in_report else "*(Note: This term wasn't flagged directly in your report, so here is its general meaning.)*"
        resp = (
            f"**{matched_term['term'].title()}** simply means **{matched_term['plain']}**.\n\n"
            f"{matched_term['detail']}\n\n{presence}"
        )
        # Include the snippet from the report where it appears
        if in_report:
            for line in report_data.get("raw_text", "").splitlines():
                if matched_term["term"].lower() in line.lower():
                    citations.append(line.strip()[:160])
                    break
        return resp, citations

    # 9. Section lookup ("Explain the impression" / "findings" / "plan")
    for sec in sections:
        t_low = sec["title"].lower()
        if any(kw in q_low and kw in t_low for kw in ["impression", "finding", "assessment", "plan", "instruction", "history", "vital"]):
            return (
                f"Here is the **{sec['title']}** section in plain English:\n\n{sec['translated'][:900]}",
                [f"Section: {sec['title']}"],
            )

    # 10. TF-IDF semantic retrieval over report sentences + general FAQs
    corpus_texts: list[str] = []
    corpus_meta: list[tuple[str, str]] = []  # (kind, text)

    for sec in sections:
        for s in re.split(r"(?<=[.!?])\s+|\n+", sec["translated"]):
            s_clean = s.strip()
            if len(s_clean) > 25:
                corpus_texts.append(s_clean)
                corpus_meta.append(("report", f"From **{sec['title']}**: {s_clean}"))

    for g in glossary_hits:
        corpus_texts.append(f"{g['term']} {g['plain']} {g['detail']}")
        corpus_meta.append(("term", f"**{g['term'].title()}** means **{g['plain']}**. {g['detail']}"))

    for faq in GENERAL_FAQS:
        corpus_texts.append(f"{faq['q']} {' '.join(faq['tags'])} {faq['a']}")
        corpus_meta.append(("faq", faq["a"]))

    if corpus_texts:
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
            matrix = vec.fit_transform(corpus_texts + [question])
            sims = cosine_similarity(matrix[-1:], matrix[:-1]).flatten()
            best_idx = int(sims.argmax())
            best_score = float(sims[best_idx])
            if best_score >= 0.14:
                kind, content = corpus_meta[best_idx]
                cite = [content[:140]] if kind == "report" else []
                return content, cite
        except Exception:
            pass

    # Friendly fallback
    return (
        "I didn't find an exact match for that phrase in your loaded report, so I don't want to guess! "
        "Try asking about a specific lab (like *'Explain my LDL'* or *'What is ferritin?'*), a highlighted medical term, "
        "*'Summarize my report'*, or *'What questions should I ask my doctor?'*.",
        [],
    )


def answer_question(
    question: str,
    report_data: dict[str, Any],
    history: list[dict[str, str]] | None = None,
    llm_config: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Answer a patient FAQ question grounded in the currently loaded medical report."""
    q = (question or "").strip()
    if not q:
        raise ValueError("Please enter a question.")

    llm_reply, engine_used = _call_optional_llm(q, report_data, history or [], llm_config)
    if llm_reply:
        return {
            "answer": llm_reply,
            "citations": ["Answered using your configured AI provider grounded in the report."],
            "follow_ups": _suggest_followups(report_data, exclude_q=q),
            "engine": engine_used,
        }

    answer, citations = _local_answer(q, report_data)
    return {
        "answer": answer,
        "citations": citations,
        "follow_ups": _suggest_followups(report_data, exclude_q=q),
        "engine": "local",
    }
