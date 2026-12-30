# ClearChart — Complete Project Documentation

> **ClearChart** is a privacy-first web application that parses complex, jargon-heavy electronic medical reports and translates them into calm, plain English — complete with visual lab range bars, negation-aware safety checks, a report-grounded FAQ chatbot, and a printable Doctor Visit Question Sheet.

---

## Table of Contents

1. [What Is the Use of This Project?](#1-what-is-the-use-of-this-project)
2. [How the Web App Works Inside](#2-how-the-web-app-works-inside)
3. [System Architecture & Data Flow](#3-system-architecture--data-flow)
4. [AI, ML & NLP Concepts Used](#4-ai-ml--nlp-concepts-used)
5. [Web Development, Security & Accessibility Concepts](#5-web-development-security--accessibility-concepts)
6. [Testing Concepts & Quality Assurance](#6-testing-concepts--quality-assurance)
7. [Complete File-by-File Guide](#7-complete-file-by-file-guide)
8. [How to Run (One-Click `.bat` vs. VS Code)](#8-how-to-run-one-click-bat-vs-vs-code)
9. [GitHub Upload Guide](#9-github-upload-guide)
10. [Limitations & Future Enhancements](#10-limitations--future-enhancements)

---

## 1. What Is the Use of This Project?

Medical reports are written for doctors, not for patients. Blood panels, X-ray notes, ultrasounds, and discharge summaries often contain intimidating terms like *mild cardiomegaly*, *hepatic steatosis*, *cholelithiasis*, *bibasilar atelectasis*, or prescription abbreviations like *PO BID PRN*. Many patients end up searching random terms online and worrying unnecessarily.

**ClearChart bridges that communication gap by helping users:**
- **Reduce confusion & anxiety:** Converts technical jargon into calm, everyday English and highlights reassuring words like *"unremarkable"*, *"benign"*, or *"negative"*.
- **Visualize lab numbers clearly:** Shows every blood value on a color-coded range bar (**Low / Normal / High / Critical**) with common non-scary reasons a value might shift.
- **Decode prescriptions:** Translates abbreviations like `PO`, `QD`, `BID`, `QHS`, and `PRN` into clear instructions.
- **Prepare for doctor visits:** Builds a customizable, printable **Doctor Visit Question Checklist**.
- **Ask follow-up questions safely:** Provides a report-grounded FAQ chatbot that cites exact lines from the report instead of random web pages.
- **Keep health data private:** Runs **100% locally** on your computer by default — no report is uploaded to third-party servers.
- **Support accessibility:** Offers 3 reading levels, larger text (`A+`), light/dark themes, keyboard navigation, Voice Input, and Read Aloud (text-to-speech).

**Who benefits:** Everyday patients, family caregivers helping older relatives, and medical/nursing students checking terminology. *(Strictly educational — never replaces a doctor's diagnosis.)*

---

## 2. How the Web App Works Inside

### Main Views (Top Navbar)
1. **Translator**
   - **Input Stage:** Drag & drop a file (`.pdf`, `.txt`, `.csv`, `.json`, up to 5 MB), paste raw medical text, or click one of **4 built-in fictional sample reports**.
   - **Reading Level Selector:** Choose **Simple** (everyday language), **Standard** (clear adult explanation), or **Detailed** (educational detail keeping original medical terms in parentheses).
   - **Results Workspace (4 Tabs):**
     - **Plain Summary:** Narrative overview, *What Looks Good*, *Worth Discussing*, *Medications Translated*, and an interactive **Doctor Visit Question Checklist** (check off or add custom questions).
     - **Lab Results:** Visual range gauge bars, status filter chips (`All`, `Needs Attention`, `Normal`), search box, summary distribution bar, and expandable explanations.
     - **Side-by-Side:** Original clinical report next to the plain-English translation (toggleable to Stacked View). Click any underlined medical term for a popover explanation or send it directly to the chatbot.
     - **Terms Decoded:** All detected jargon grouped into clean category cards.
   - **Report FAQ Assistant (Sidebar / Mobile Drawer):** Answers questions strictly from the loaded report with inline *"From your report"* citations, dynamic follow-up chips, copy button, clear button, and optional browser Voice Input.
   - **Exports:** Read Aloud (text-to-speech), Copy summary, Export `.md`, and Print Doctor Sheet (`@media print` layout).
2. **Glossary** — Searchable reference guide covering all **136 medical terms** and **35 lab tests**.
3. **History** — Privately saves past translations in the browser's `localStorage` with a one-click *Clear All History* button.
4. **Settings (Gear Icon)** — Optional bridge to connect **Ollama** (local LLM), **OpenAI**, or **Google Gemini** (API key stored only in `sessionStorage`).

---

## 3. System Architecture & Data Flow

```mermaid
flowchart LR
    U["User\n(Paste or Upload PDF/TXT/CSV/JSON)"] --> F["Frontend SPA\n(index.html + styles.css + app.js)"]
    F -->|"POST /api/translate or /api/upload"| A["Flask Server\n(backend/app.py)"]
    A --> P["Parser & Translator\n(backend/parser.py)"]
    P --> K["Clinical Knowledge Base\n(backend/medical_knowledge.py)"]
    P -->|"Summary, Labs, Highlights,\nMedications, Questions"| F
    F -->|"POST /api/chat"| C["FAQ Chatbot\n(backend/chatbot.py)"]
    C -->|"Intent Rules + TF-IDF\nCosine Similarity"| K
    C -.->|"Optional"| LLM["Ollama / OpenAI / Gemini"]
    C -->|"Answer + Citations + Follow-ups"| F
```

---

## 4. AI, ML & NLP Concepts Used

> **Honest Technical Note:** ClearChart does **not** train a neural network or deep learning model from scratch. Instead, it uses **Classical NLP, Rule-Based AI, and Vector-Based Information Retrieval (`scikit-learn` TF-IDF)** — plus an optional plug-in for modern LLMs.

| Concept | Simple English Meaning | Where Used |
|---|---|---|
| **Text Parsing & Segmentation (NLP)** | Breaks raw text into structured sections, sentences, numbers, units, and reference ranges. | `backend/parser.py` |
| **Dictionary Entity Recognition & Longest-Match** | Finds medical phrases inside text, matching longer phrases first (`minimal bilateral pleural effusions` before `effusion`) with zero overlaps. | `find_jargon_matches()` (136 terms) |
| **Negation Detection (Clinical NLP)** | Distinguishes *"has pneumothorax"* from *"No pneumothorax is seen"* or *"ruled out"* so reassuring notes never cause false alarms. | `detect_red_flags()` (10 urgent rules) |
| **Intent Classification (Rule-Based Routing)** | Detects what the user is asking (summary, worried/urgent, abnormal labs, medications, specific lab/term, doctor questions). | `backend/chatbot.py` |
| **TF-IDF Vectorization (ML / IR)** | Converts sentences into numerical vectors highlighting important, distinctive words while ignoring filler words (*"the"*, *"is"*, *"and"*). | `scikit-learn` `TfidfVectorizer(ngram_range=(1, 2))` |
| **Cosine Similarity (Vector Retrieval)** | Measures similarity (`0` to `1`) between the user's question vector and report/FAQ vectors to pick the closest factual match (abstains below threshold `0.14`). | `cosine_similarity()` in `backend/chatbot.py` |
| **Grounded / RAG-Style Answering** | Grounds every answer in the loaded report and displays exact source citations instead of guessing. | Chatbot responses & UI citations |
| **Readability Scoring (Linguistics)** | Quantifies text difficulty using sentence length and syllable counts. | **Flesch-Kincaid Grade Level** (before vs. after) |
| **Optional LLM Integration (GenAI)** | Sends parsed report context + a safety system prompt to an external/local LLM only when explicitly enabled. | Ollama / OpenAI / Gemini bridge in `chatbot.py` |

**Why this design works well:** Runs offline, costs **$0**, responds in milliseconds, is deterministic and easy to unit-test, and avoids hallucinating medical claims.

---

## 5. Web Development, Security & Accessibility Concepts

| Concept | Simple Explanation |
|---|---|
| **Client–Server Architecture** | Browser frontend communicates with Python Flask backend over HTTP. |
| **REST API Design** | Clean JSON endpoints: `GET /api/health`, `/api/samples`, `/api/glossary`; `POST /api/translate`, `/api/upload`, `/api/chat`. |
| **Single-Page Application (SPA)** | Instant switching across *Translator*, *Glossary*, and *History* without full page reloads. |
| **File & Binary Parsing** | Supports `.txt` (UTF-8/Latin-1), `.csv`, `.json` (nested JSON flattener), and `.pdf` (`pypdf` optional + built-in `zlib` `FlateDecode` binary stream parser). |
| **Data Normalization** | Maps diverse lab ranges (`70-99`, `4.0–5.6`, `<100`, `>=60`) onto a unified `2%–98%` visual gauge scale. |
| **Lazy Loading** | `scikit-learn` imports only when TF-IDF fallback runs, keeping server startup fast. |
| **Browser Storage & Web APIs** | `localStorage` (history, theme, font size), `sessionStorage` (optional API key), `SpeechSynthesis` (Read Aloud), `SpeechRecognition` (Voice Input), Clipboard API, `Blob` download, `window.print()`. |
| **Modern Design System** | CSS custom properties for light/dark themes, responsive Grid/Flexbox, frosted-glass navbar, smooth animations (`prefers-reduced-motion` safe), and `@media print` styling. |
| **Accessibility (a11y)** | Semantic HTML, skip-to-content link, ARIA labels/live regions, keyboard-accessible dropzone & jargon terms, WCAG-friendly contrast, and `A+` font-size toggle. |
| **Security & Validation** | XSS prevention via `escapeHtml()` before rendering untrusted text, 5 MB upload cap (`HTTP 413`), malformed JSON checks (`HTTP 400`), JSON 404 for unknown `/api/*` routes, and local-first privacy. |
| **Automation Scripting** | `Start_ClearChart.bat` automates folder navigation, server startup, timed browser launch, and error pausing. |

---

## 6. Testing Concepts & Quality Assurance

**Automated test result: 26 / 26 passing** (`tests/test_app.py` + `tests/test_comprehensive.py`), plus real file uploads and live browser E2E checks:

- **Unit Testing:** Individual tests for `_parse_ref_range`, `_compute_lab_status`, `flesch_kincaid_grade`, `extract_labs`, and `find_jargon_matches`.
- **Boundary-Value Analysis:** Exact cutoffs (`100` vs `<100`, `60` vs `>60`, critical thresholds, gauge clamping `2%–98%`).
- **Schema & Integrity Testing:** Verified all **35 labs**, **136 jargon terms**, and **8 FAQs** have valid fields, ordered bounds, and zero duplicates.
- **Differential & Metamorphic Testing:** Every single one of the **10 urgent terms** verified affirmed (must trigger) vs. negated prefix vs. negated suffix vs. discharge warning (must not trigger); reading-level invariants; direct Python vs. HTTP API parity; idempotency.
- **Security & Error Testing:** XSS payload checks, static verification of `escapeHtml()` and absence of `eval()`/`new Function()`, malformed JSON (`400`), empty/scanned PDF handling (`400`), >5 MB upload (`413`), unknown `/api/*` (`404`), SPA fallback (`200`).
- **Real File Upload Tests:** Tested `.txt`, `.csv`, `.json`, and compressed FlateDecode `.pdf` — all returned `HTTP 200` and extracted accurately.
- **Live Browser E2E Verification:** Tested landing page, samples, Lab filters, Side-by-Side term popover, chatbot citations, Detailed mode, Glossary search, and real PDF/TXT file uploads with zero console errors.

**Bugs Caught & Fixed During Testing:**
1. Binary `FlateDecode` PDF streams ending in `\r` got truncated by regex → fixed safe EOL stripping in `parser.py`.
2. JSON uploads parsed 0 labs due to quotes/commas → added `_flatten_json_to_lines()`.
3. Flask static route shadowed SPA fallback → added `@app.errorhandler(404)` (JSON for `/api/*`, `index.html` for SPA).
4. Uppercase 2-letter abbreviations (`PO`, `QD`) missed matching → fixed word-boundary matching in `find_jargon_matches()`.
5. Inline semicolon/sentence-separated labs were skipped → added segment splitting in `extract_labs()`.
6. Repeated word `"diabetes range range"` and faint unselected pill contrast → fixed in `parser.py` and `styles.css`.

---

## 7. Complete File-by-File Guide

| File / Folder | Purpose |
|---|---|
| `Start_ClearChart.bat` | One-click Windows launcher (starts Flask + opens browser automatically). |
| `requirements.txt` | Python dependencies (`flask`, `flask-cors`, `scikit-learn`, `requests`). |
| `README.md` | Quick-start overview for GitHub visitors. |
| `PROJECT_DOCUMENTATION.md` | This complete technical & concept guide. |
| `VIVA_GUIDE.md` | Concise presentation pitch & Top 10 Viva Q&A. |
| `.gitignore` | Prevents `__pycache__/`, `*.pyc`, `.env`, and `.venv/` from being pushed to GitHub. |
| `backend/app.py` | Flask REST API server & static file host. |
| `backend/parser.py` | PDF/TXT/CSV/JSON extraction, lab parser, jargon translator, readability scorer, negation-aware red-flag detector. |
| `backend/medical_knowledge.py` | Structured database: 35 labs, 136 jargon/med/abbreviation terms, 10 urgent rules, 8 FAQs. |
| `backend/chatbot.py` | Hybrid intent + TF-IDF cosine similarity FAQ chatbot + optional LLM bridge. |
| `backend/sample_reports.py` | 4 fictional sample electronic medical reports. |
| `frontend/index.html` | Single-page HTML structure (navbar, hero, workspace, chatbot, glossary, history, modals, footer). |
| `frontend/styles.css` | Design system, themes, animations, responsiveness, and print stylesheet. |
| `frontend/js/api.js` | Fetch wrapper for backend REST API. |
| `frontend/js/app.js` | Interactive UI logic, safe HTML escaping, popovers, chat, exports, history. |
| `sample_uploads/` | 4 ready-to-upload sample files (`.txt`, `.csv`, `.json`, `.pdf`). |
| `tests/test_app.py` | 8 integration tests. |
| `tests/test_comprehensive.py` | 18 unit, schema, boundary, security, and differential tests. |

---

## 8. How to Run (One-Click `.bat` vs. VS Code)

Both methods run the **exact same Flask server**:

### Option A: One-Click Launcher (Easiest)
Double-click **`Start_ClearChart.bat`** in this folder. Inside, it simply automates:
1. `cd /d "%~dp0"` → moves into the project folder automatically.
2. `timeout /t 2` → waits 2 seconds for Flask to boot, then opens `http://127.0.0.1:5000` in your default browser.
3. `python backend\app.py` → starts the server.
4. `pause` → keeps the window open if an error ever happens.

### Option B: VS Code Terminal (Manual)
1. Open this folder in VS Code.
2. Open the Terminal and run:
   ```powershell
   python backend/app.py
   ```
3. Open **http://127.0.0.1:5000** in your browser.

---

## 9. GitHub Upload Guide

- **Suggested Repository Name:** `clearchart-medical-report-translator`
- **Suggested Short Description:**  
  *Privacy-first web app that translates jargon-heavy medical reports into plain English with visual lab range bars, negation-aware safety checks, and a TF-IDF report-grounded FAQ chatbot.*
- **Suggested Topics / Tags:**  
  `nlp` `healthcare` `python` `flask` `scikit-learn` `tfidf` `medical-reports` `chatbot` `plain-language` `privacy-first`
- **Before pushing:**
  - Confirm `.gitignore` is present (already included in this folder).
  - Never commit real personal medical reports or API keys — all sample data included here is 100% fictional.
- **Quick push commands:**
  ```powershell
  git init
  git add .
  git commit -m "Initial commit: ClearChart Medical Report Translator"
  git branch -M main
  git remote add origin https://github.com/<your-username>/clearchart-medical-report-translator.git
  git push -u origin main
  ```

---

## 10. Limitations & Future Enhancements

**Current Limitations:**
- Scanned/image-only PDFs do not have OCR yet (users see a helpful fallback message to paste text directly).
- Reference ranges are general adult benchmarks and vary slightly by lab, age, and biological sex.
- Live external LLM mode (OpenAI/Gemini/Ollama) requires user credentials or a running local Ollama instance.

**Future Roadmap:**
- OCR support (Tesseract / EasyOCR) for scanned PDFs and phone photos of paper reports.
- Multi-language translations (Hindi, Hinglish, Spanish, etc.).
- Multi-report trend charts tracking lab values over time.
- Optional fine-tuned biomedical NLP models (e.g., BioBERT/FLAN-T5) trained on de-identified datasets such as Synthea or MIMIC-IV.
- Age- and sex-adjusted lab reference ranges.

---

*Educational tool only — ClearChart does not provide medical diagnoses, prescriptions, or emergency triage.*
