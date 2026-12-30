# ClearChart — Patient-Friendly Medical Report Translator

ClearChart is a **privacy-first local web app** that parses complex, jargon-heavy electronic medical reports (lab panels, radiology/imaging reports, ultrasounds, and discharge summaries) and translates them into calm, plain English — complete with visual lab range bars, negation-aware safety checks, a report-grounded FAQ chatbot, and a printable Doctor Visit Prep Sheet.

> **Educational Prototype:** ClearChart explains medical terminology and lab ranges to help patients prepare for conversations with clinicians. It does **not** diagnose conditions, prescribe treatment, or replace licensed medical advice.

---

## Screenshots

### Landing Page — Upload, Paste & Fictional Sample Reports
![ClearChart landing page with frosted navbar, upload/paste card, reading-level toggle, and 4 sample reports](screenshots/home.png)

### Lab Results — Visual Range Gauge Bars & Reading-Level Summary
![ClearChart Lab Results view showing overview stats, Grade 7.7 to 6.8 reading improvement, and color-coded range gauge bars](screenshots/labs.png)

### Side-by-Side Translator & Report-Grounded FAQ Chatbot
![ClearChart Side-by-Side comparison with underlined medical terms alongside the Report FAQ Assistant citing the user's LDL result](screenshots/side-by-side-chat.png)

---

## Key Features

- **Smart Report Parser & File Uploads:** Paste raw clinical text or upload `.txt`, `.csv`, `.json` (nested JSON flattened automatically), or text-based `.pdf` files (up to 5 MB).
- **Lab Extraction & Visual Range Bars:** Covers **35** common lab tests & vitals (plus auto-parses unseen tests that include both a unit and reference range), normalizes ranges (`min–max`, `<`, `<=`, `>`, `>=`), classifies status (`Low`, `Normal`, `High`, `Critical`), and renders interactive range sliders (`2%–98%`).
- **Interactive Side-by-Side Translator:** Highlights **136** medical jargon terms, imaging phrases, medications, and abbreviations (`PO`, `QD`, `BID`, `PRN`, `HTN`, `GERD`, etc.) with clickable definition popovers and direct chatbot handoff.
- **3 Reading Levels + Readability Score:** Switch instantly between **Simple**, **Standard**, and **Detailed** modes with live **Flesch-Kincaid Grade Level** comparison.
- **Negation-Aware Safety Checks:** Flags **10** urgent phrases and critically out-of-range lab values while avoiding false alarms on reassuring wording like *"no pneumothorax is seen"* or *"pulmonary embolism considered unlikely."*
- **Report-Grounded FAQ Chatbot:** Local hybrid engine combining intent routing, exact report lookups, and lazy-loaded `scikit-learn` **TF-IDF + cosine similarity** retrieval. Always cites exact report snippets and abstains when confidence is low. Optionally connects to **Ollama**, **OpenAI**, or **Google Gemini** in Settings.
- **Doctor Visit Prep & Accessibility:** Customizable question checklist, medication abbreviation decoder, Read Aloud (text-to-speech), optional Voice Input, `.md` export, `@media print` Doctor Sheet, Light/Dark themes, `A+` text-size toggle, keyboard navigation, and private `localStorage` History.
- **Privacy First:** Runs **100% locally** by default — zero mandatory API keys and no report data sent to external servers.

---

## Project Structure

```text
ClearChart-Medical-Translator/
├── Start_ClearChart.bat        # One-click Windows launcher (starts server + opens browser)
├── backend/
│   ├── app.py                  # Flask REST API + static host (5 MB upload cap, JSON 404s)
│   ├── parser.py               # PDF/TXT/CSV/JSON extraction, lab & jargon parser, readability
│   ├── chatbot.py              # Hybrid intent + TF-IDF chatbot + optional LLM bridge
│   ├── medical_knowledge.py    # 35 labs, 136 jargon/med terms, 10 urgent rules, 8 FAQs
│   └── sample_reports.py       # 4 fictional, de-identified sample medical reports
├── frontend/
│   ├── index.html              # Accessible single-page app shell
│   ├── styles.css              # Modern light/dark design system + @media print layout
│   └── js/
│       ├── api.js              # REST API fetch client
│       └── app.js              # Interactive UI, XSS-safe escaping, popovers, chat & exports
├── sample_uploads/             # Ready-to-test .txt, .csv, .json, and compressed .pdf files
├── screenshots/                # UI screenshots displayed in this README
├── tests/
│   ├── test_app.py             # 8 end-to-end integration tests
│   └── test_comprehensive.py   # 18 unit, schema, boundary, security & differential tests
├── PROJECT_DOCUMENTATION.md    # Complete beginner-friendly technical & concept guide
├── VIVA_GUIDE.md               # Presentation pitch & Top 10 Viva Q&A
├── requirements.txt
└── .gitignore
```

---

## Quick Start

### Option 1: One-Click Launcher (Windows)
Double-click **`Start_ClearChart.bat`** — it starts the Flask server and automatically opens `http://127.0.0.1:5000` in your browser.

### Option 2: Terminal / VS Code
```bash
pip install -r requirements.txt
python backend/app.py
```
Then open **http://127.0.0.1:5000** in your browser.

*(Try any of the 4 fictional sample reports on the home screen, or drag & drop files from `sample_uploads/`.)*

---

## Running Tests

```bash
python tests/test_app.py
python tests/test_comprehensive.py
```

**Latest verification:** **26 / 26 automated tests passing** (unit, schema, boundary, XSS security, negation differential, HTTP parity, and multipart uploads for `.txt`, `.csv`, `.json`, and `.pdf`), plus live browser E2E checks with zero console errors.

---

## Optional Live AI Mode

Click the **Settings** gear icon in the top bar to optionally connect:
- **Ollama** (local LLM server, e.g., `llama3.2`)
- **OpenAI API** (e.g., `gpt-4o-mini`)
- **Google Gemini API** (e.g., `gemini-2.0-flash`)

API keys entered in Settings stay only in your browser's `sessionStorage` and fall back gracefully to the local engine if unavailable.

---

## Known Limitations & Roadmap

This project is an educational MVP using classical NLP (regex + negation rules + dictionary matching) and TF-IDF retrieval — **not** a trained deep-learning clinical model:
- **Scanned/image-only PDFs:** No OCR yet (shows a helpful prompt to paste text manually).
- **Complex multi-column hospital PDF tables:** May need manual pasting or `pypdf` for unusual layouts.
- **Specialty/regional jargon & units:** Covers common English terms and standard adult ranges (uses report-listed ranges whenever present).
- **Deep multi-part reasoning:** Best handled via optional Ollama/OpenAI/Gemini mode.

**Planned upgrades:** Tesseract/EasyOCR for scanned PDFs, multi-column table parsing, expanded regional lab shorthand (`FBS`, `PPBS`, `ESR`, `TLC`, etc.), multi-language translation, and multi-report trend charts.

---

## Additional Documentation

- **[PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md)** — Full architecture, AI/ML/NLP concepts, security, testing, and GitHub notes.
- **[VIVA_GUIDE.md](VIVA_GUIDE.md)** — Presentation summary & Top 10 Q&As.

## Medical Disclaimer

ClearChart is strictly an educational tool designed to improve patient-doctor communication. It does not provide medical diagnoses, treatment recommendations, or emergency triage.
