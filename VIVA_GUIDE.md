# ClearChart — Project Presentation & Viva Guide

> **One-Line Pitch:** ClearChart is a privacy-first, local web application that parses jargon-heavy electronic medical reports (labs, radiology, ultrasounds, discharge summaries) and translates them into calm, plain English — complete with visual lab range bars, a report-grounded FAQ chatbot, and a printable Doctor Visit Sheet.

---

## 1. Problem Statement & Motivation

Patients routinely receive electronic health reports packed with technical terms (*"mild bibasilar atelectasis"*, *"hepatic steatosis"*, *"cholelithiasis"*, *"PO BID PRN"*), raw lab values, and terse radiologist notes. This causes unnecessary anxiety and leaves patients unprepared for short doctor appointments.

**Goal:** Build a fast, private, accurate, and accessible tool that:
- Converts clinical jargon into patient-friendly language across 3 reading levels.
- Visualizes lab values relative to normal/critical ranges.
- Avoids false alarms using negation-aware safety checks.
- Answers follow-up questions strictly grounded in the uploaded report.
- Runs **100% locally** with zero mandatory API keys or cloud uploads.

---

## 2. System Architecture

```mermaid
flowchart LR
    U["Patient / User\n(Paste or Upload PDF/TXT/CSV/JSON)"] --> F["Frontend SPA\n(index.html + styles.css + app.js)"]
    F -->|"POST /api/translate or /api/upload"| A["Flask REST API\n(backend/app.py)"]
    A --> P["Parser & Translator\n(backend/parser.py)"]
    P --> K["Clinical Knowledge Base\n(backend/medical_knowledge.py)"]
    P -->|"Summary, Labs, Highlights,\nMedications, Questions"| F
    F -->|"POST /api/chat"| C["Hybrid FAQ Chatbot\n(backend/chatbot.py)"]
    C -->|"Intent Rules + TF-IDF\nCosine Similarity"| K
    C -.->|"Optional"| LLM["Ollama / OpenAI / Gemini"]
    C -->|"Answer + Citations + Follow-ups"| F
```

---

## 3. Tech Stack

| Layer | Technology | Why Chosen |
|---|---|---|
| **Backend** | Python 3.12 + Flask + `flask-cors` | Lightweight, fast startup, easy REST API & static file hosting |
| **NLP & Retrieval** | Regex + Longest-Match + `scikit-learn` TF-IDF & Cosine Similarity | Deterministic, offline, explainable, zero hallucinations |
| **File Parsing** | UTF-8/Latin-1, `json` flattener, `pypdf` (optional) + built-in `zlib` `FlateDecode` PDF parser | Zero heavy dependencies required |
| **Frontend** | HTML5 + Modern CSS3 + Modular ES6 JS | Zero build step, instant loading, full accessibility & dark mode |
| **Optional LLM** | `requests` bridge to Ollama, OpenAI, or Google Gemini | Extensible for conversational replies if user provides credentials |
| **Testing** | Python `unittest` + Flask test client + `node --check` | Automated unit, boundary, security, differential & API checks |

---

## 4. File-by-File Breakdown

| File / Folder | Responsibility |
|---|---|
| `Start_ClearChart.bat` | One-click Windows launcher; starts the Flask server and opens `http://127.0.0.1:5000`. |
| `backend/app.py` | Flask server & REST endpoints (`/api/health`, `/api/samples`, `/api/translate`, `/api/upload`, `/api/chat`, `/api/glossary`), 5 MB upload cap, SPA fallback & JSON 404 handler. |
| `backend/parser.py` | File text extraction, JSON flattening, section splitting, lab value & reference range parsing, gauge positioning (`2%–98%`), jargon span highlighting, Flesch-Kincaid grade calculation, medication decoding, negation-aware red-flag detection, and question generation. |
| `backend/medical_knowledge.py` | Structured clinical dictionary: **35** lab tests & vitals, **136** medical terms/abbreviations/medications, **10** urgent red-flag rules, and **8** general FAQs. |
| `backend/chatbot.py` | Report-grounded FAQ chatbot combining structured intents, exact lab/term/section lookups, lazy-loaded `scikit-learn` TF-IDF retrieval, citation extraction, follow-up chips, and optional LLM bridge. |
| `backend/sample_reports.py` | **4** fictional, de-identified reports (Annual Lab Panel, Chest X-Ray, Abdominal Ultrasound, Urgent Visit Discharge Summary). |
| `frontend/index.html` | Single-page accessible shell: glass navbar, hero, upload card, sample strip, feature highlights, results workspace, chatbot sidebar, Glossary/History views, popover, settings modal, and footer. |
| `frontend/styles.css` | Design system (`Plus Jakarta Sans`, `Inter`, `JetBrains Mono`), clinical teal palette, light/dark themes, soft layered shadows, animations (`prefers-reduced-motion` safe), responsive breakpoints, and `@media print` Doctor Sheet layout. |
| `frontend/js/api.js` | Clean `fetch()` wrapper for all backend API routes. |
| `frontend/js/app.js` | All client interactivity: file upload & drag-drop, safe HTML escaping (XSS defense), reading-level toggle, lab filters, expandable explanations, term popovers, chatbot UI, Read Aloud, Voice Input, `.md` export, Print Doctor Sheet, Glossary search, and `localStorage` History. |
| `sample_uploads/` | 4 ready-to-test files (`.txt`, `.csv`, `.json`, and compressed `.pdf`). |
| `tests/test_app.py` | 8 end-to-end integration tests. |
| `tests/test_comprehensive.py` | 18 unit, schema, boundary, security/XSS, and differential tests. |

---

## 5. Key Algorithms & Engineering Details

1. **Longest-Match Non-Overlapping Highlighting**  
   Jargon entries are sorted longest-first (`minimal bilateral pleural effusions` before `pleural effusion` before `effusion`) and tracked against occupied character spans so nested highlights never collide. Two-letter abbreviations (`PO`, `QD`, `DM`, `HX`) use strict word-boundary matching so words like `"post"` never falsely trigger `"po"`.
2. **Negation-Aware Red-Flag Detection**  
   Before raising an urgent alert, each sentence is checked for negation prefixes (`no`, `without`, `negative for`, `denies`, `absent`), negation suffixes (`unlikely`, `ruled out`, `not seen`), and discharge warning phrases (`return immediately for...`).
3. **Reference Range Parsing & Gauge Normalization**  
   Supports `min–max`, `<max`, `<=max`, `>min`, `>=min`, Unicode dashes/inequalities, strict threshold boundary checks (e.g., `100` with `<100` is flagged **High**), and explicit `H`/`L` flags. Values are mapped onto a `2%–98%` slider scale where `25%–75%` represents the normal zone.
4. **Hybrid FAQ Chatbot (Intent + TF-IDF)**  
   Routes common intents first (summary, worried/urgent, normal findings, abnormal labs, doctor questions, medications, exact lab/term/section lookups), then falls back to `scikit-learn` `TfidfVectorizer(ngram_range=(1, 2))` + cosine similarity over report sentences, matched glossary items, and FAQs. Lazy-loading `scikit-learn` keeps server startup fast.
5. **Readability Metric**  
   Uses the **Flesch-Kincaid Grade Level** formula to compare original clinical complexity against the translated plain-English version.
6. **Security & Privacy**  
   - 100% local processing by default (no external calls unless the user enters an API key).
   - API keys entered in Settings are stored only in browser `sessionStorage`.
   - All untrusted report content is escaped with `escapeHtml()` before DOM rendering (prevents XSS).
   - 5 MB upload size limit (`HTTP 413`).

---

## 6. Testing & Verification Summary

- **26 / 26 automated tests passed** (`test_app.py`: 8/8, `test_comprehensive.py`: 18/18):
  - Knowledge-base schema integrity (no duplicate aliases/terms, valid bounds).
  - Unit & boundary tests (reference ranges, strict inequalities, gauge clamping, dedup, readability bounds, upload extractors).
  - Differential tests (all 10 urgent terms tested affirmed vs. negated prefix vs. negated suffix vs. safety instruction; reading-level invariants; direct Python vs. HTTP API parity).
  - Security & error handling (XSS escaping checks, malformed JSON `400`, >5 MB `413`, unknown `/api/*` `404`, SPA fallback `200`).
- **Real file uploads tested:** `.txt`, `.csv`, `.json`, and compressed FlateDecode `.pdf` — all HTTP `200`.
- **Live browser E2E tested:** Landing page, sample cards, Lab filters, Side-by-Side popovers, FAQ chatbot citations, Detailed mode, Glossary search, PDF/TXT uploads — zero console errors.

**Notable Bugs Caught & Fixed During Testing:**
1. Binary `FlateDecode` PDF streams ending in `\r` were truncated by the regex — fixed to strip trailing EOL bytes safely only during `zlib.decompress` fallback.
2. JSON uploads returned 0 parsed labs because of quoted syntax — added `_flatten_json_to_lines()`.
3. Flask's default static route shadowed the SPA fallback — added `@app.errorhandler(404)` returning JSON for `/api/*` and `index.html` for page routes.
4. Uppercase 2-letter medical abbreviations (`PO`, `QD`) missed matching without case adjustment — fixed in `find_jargon_matches()`.
5. Inline semicolon/sentence-separated labs were skipped — added segment splitting in `extract_labs()`.

---

## 7. Top 10 Viva / Presentation Q&A

**Q1: Did you train a machine learning model?**  
*No — we intentionally built a hybrid rule-based NLP + TF-IDF cosine similarity retrieval system backed by a curated clinical dictionary (35 labs, 136 terms, 10 urgent rules). For high-stakes medical terminology, deterministic grounded rules avoid hallucinations, work offline, respond in milliseconds, and cost nothing. We also included an optional LLM bridge (Ollama/OpenAI/Gemini) for users who want generative replies.*

**Q2: How do you prevent false emergency alerts?**  
*Through negation-aware red-flag detection. Sentences containing urgent terms are inspected for prefixes like `"no"`, `"without"`, or `"denies"`, suffixes like `"ruled out"` or `"unlikely"`, and discharge warning phrases like `"return immediately for..."`. This is verified differentially for every urgent term in `test_comprehensive.py`.*

**Q3: How does the chatbot avoid making up answers (hallucinating)?**  
*It retrieves strictly from the parsed report, matched glossary terms, and curated FAQs using intent routing + TF-IDF cosine similarity. Below the confidence threshold (`0.14`), it honestly replies that it did not find an exact match and suggests better queries.*

**Q4: How does it handle privacy?**  
*By default, zero data leaves the user's computer. Parsing, translation, chatbot retrieval, and history (`localStorage`) all stay local.*

**Q5: What happens if a user uploads a scanned PDF image?**  
*The app detects that no readable text stream is present and shows a clear message advising the user to paste the text or install `pypdf`. Adding OCR (Tesseract/EasyOCR) is a planned future enhancement.*

**Q6: How do you measure whether the translation is actually simpler?**  
*Using the **Flesch-Kincaid Grade Level** readability score computed before and after translation.*

**Q7: How did you protect the web app against XSS attacks?**  
*Every untrusted string (original report lines, translated text, filenames, user chat messages) passes through `escapeHtml()` before DOM insertion, verified with static and payload tests.*

**Q8: Why use Flask + vanilla JS instead of a heavy frontend framework?**  
*Fast startup, zero build step, no `node_modules` bloat, offline reliability, and easy readability for anyone inspecting the codebase.*

**Q9: What makes your testing rigorous?**  
*Beyond basic happy-path tests, we implemented schema validation, boundary-value analysis (`<100`, critical thresholds), negation differential testing across every urgent rule, HTTP parity checks, real multipart uploads across 4 file formats, and live browser E2E checks.*

**Q10: What are the limitations / disclaimer?**  
*ClearChart is an educational translator, not a diagnostic tool. Reference ranges can vary by lab, age, and sex, so users are always encouraged to review results with a licensed clinician.*

---

## 8. Future Enhancements

- **OCR for Scanned PDFs & Photos:** Integrate Tesseract OCR or PaddleOCR so phone photos of paper lab reports work directly.
- **Multi-Language Output:** Translate plain-English summaries into Hindi, Hinglish, Spanish, Marathi, etc.
- **Multi-Report Trend Charts:** Upload past and current lab PDFs to plot HbA1c, LDL, ALT, or Vitamin D over time.
- **Fine-Tuned Biomedical NLP:** Optionally evaluate BioBERT / ClinicalBERT or a locally fine-tuned small LLM on de-identified datasets (e.g., Synthea) to complement rule-based extraction.
- **Sex- & Age-Adjusted Reference Ranges:** Tailor ranges automatically when patient demographics are detected.

---

*Built with ClearChart — Local-first, transparent, patient-friendly healthcare communication.*
