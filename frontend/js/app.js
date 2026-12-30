/**
 * ClearChart — Interactive Patient-Friendly Medical Report Translator
 * All untrusted report content is safely HTML-escaped prior to DOM insertion.
 */
(() => {
  const HISTORY_KEY = "clearchart_history_v1";
  const THEME_KEY = "clearchart_theme_v1";
  const FONT_KEY = "clearchart_largefont_v1";
  const LLM_SESSION_KEY = "clearchart_llm_cfg_v1";

  const state = {
    samples: [],
    readingLevel: "simple",
    currentReport: null,
    currentTitle: "Your Plain-English Report",
    chatHistory: [],
    labFilter: "all",
    labSearch: "",
    glossaryData: null,
    glossaryType: "all",
    popoverTerm: null,
    isSpeaking: false,
    llmConfig: { provider: "local", base_url: "http://localhost:11434", api_key: "", model: "" },
  };

  // ---------- Utility helpers ----------
  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /** Safe lightweight markdown formatter for bot replies (escapes HTML first). */
  function renderSafeMarkdown(text) {
    const escaped = escapeHtml(text);
    const lines = escaped.split(/\r?\n/);
    const html = [];
    let inUl = false;
    let inOl = false;

    const closeLists = () => {
      if (inUl) { html.push("</ul>"); inUl = false; }
      if (inOl) { html.push("</ol>"); inOl = false; }
    };

    const inlineFmt = (s) =>
      s
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*([^*]+?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+?)`/g, "<code>$1</code>");

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        closeLists();
        continue;
      }
      if (/^[-•]\s+/.test(line)) {
        if (inOl) { html.push("</ol>"); inOl = false; }
        if (!inUl) { html.push("<ul>"); inUl = true; }
        html.push(`<li>${inlineFmt(line.replace(/^[-•]\s+/, ""))}</li>`);
      } else if (/^\d+\.\s+/.test(line)) {
        if (inUl) { html.push("</ul>"); inUl = false; }
        if (!inOl) { html.push("<ol>"); inOl = true; }
        html.push(`<li>${inlineFmt(line.replace(/^\d+\.\s+/, ""))}</li>`);
      } else {
        closeLists();
        html.push(`<p>${inlineFmt(line)}</p>`);
      }
    }
    closeLists();
    return html.join("");
  }

  function showToast(msg) {
    const t = $("toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(t._timer);
    t._timer = setTimeout(() => { t.hidden = true; }, 2600);
  }

  function showAlert(id, msg) {
    const el = $(id);
    if (!msg) { el.hidden = true; el.textContent = ""; return; }
    el.textContent = msg;
    el.hidden = false;
  }

  // ---------- Theme & Accessibility ----------
  function initPreferences() {
    const savedTheme = localStorage.getItem(THEME_KEY) || "light";
    document.documentElement.setAttribute("data-theme", savedTheme);
    updateThemeIcon(savedTheme);

    if (localStorage.getItem(FONT_KEY) === "1") {
      document.documentElement.style.setProperty("--font-scale", "1.12");
      $("fontSizeBtn").classList.add("active");
    }

    try {
      const savedLlm = JSON.parse(sessionStorage.getItem(LLM_SESSION_KEY) || "null");
      if (savedLlm && savedLlm.provider) state.llmConfig = savedLlm;
    } catch (_) {}
    updatePrivacyLabel();
  }

  function updateThemeIcon(theme) {
    $("themeIcon").innerHTML =
      theme === "dark"
        ? '<circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>'
        : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  }

  function updatePrivacyLabel() {
    const p = state.llmConfig.provider || "local";
    if (p === "local") {
      $("privacyBadgeText").textContent = "Processed locally — your report stays private on your device";
      $("chatEngineLabel").textContent = "Local Smart Engine • Report-Grounded";
    } else if (p === "ollama") {
      $("privacyBadgeText").textContent = "Local report parsing + local Ollama chatbot";
      $("chatEngineLabel").textContent = `Ollama (${state.llmConfig.model || "llama3.2"}) • Local`;
    } else {
      $("privacyBadgeText").textContent = `Local parsing • Chat uses your ${p.toUpperCase()} API key`;
      $("chatEngineLabel").textContent = `${p.toUpperCase()} API • Report-Grounded`;
    }
  }

  // ---------- Navigation ----------
  function switchView(viewName) {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${viewName}`));
    hidePopover();
    if (viewName === "glossary" && !state.glossaryData) loadGlobalGlossary();
    if (viewName === "history") renderHistory();
  }

  function switchSubTab(tabName) {
    document.querySelectorAll(".sub-tab").forEach((b) => {
      const isActive = b.dataset.tab === tabName;
      b.classList.toggle("active", isActive);
      b.setAttribute("aria-selected", isActive ? "true" : "false");
    });
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    hidePopover();
  }

  // ---------- Samples ----------
  async function loadSamples() {
    try {
      const data = await ClearChartAPI.getSamples();
      state.samples = data.samples || [];
      const grid = $("samplesGrid");
      grid.innerHTML = state.samples
        .map(
          (s) => `
          <button class="sample-card" type="button" data-sample-id="${escapeHtml(s.id)}">
            <span class="sample-cat">${escapeHtml(s.category)}</span>
            <h3>${escapeHtml(s.title)}</h3>
            <p>${escapeHtml(s.description)}</p>
            <span class="sample-meta">${escapeHtml(s.badge)} →</span>
          </button>`
        )
        .join("");

      grid.querySelectorAll(".sample-card").forEach((btn) => {
        btn.addEventListener("click", () => {
          const sample = state.samples.find((x) => x.id === btn.dataset.sampleId);
          if (!sample) return;
          $("reportInput").value = sample.text;
          $("clearInputBtn").hidden = false;
          state.currentTitle = sample.title;
          runTranslation(sample.text, sample.title);
        });
      });
    } catch (err) {
      console.error(err);
    }
  }

  // ---------- Reading Level Sync ----------
  function setReadingLevel(level, retranslate = false) {
    state.readingLevel = level;
    document.querySelectorAll("[data-level]").forEach((b) => b.classList.toggle("active", b.dataset.level === level));
    document.querySelectorAll("[data-level-result]").forEach((b) => b.classList.toggle("active", b.dataset.levelResult === level));
    if (retranslate && state.currentReport?.raw_text) {
      runTranslation(state.currentReport.raw_text, state.currentTitle, false);
    }
  }

  // ---------- Translate & File Upload ----------
  async function runTranslation(text, title = "Translated Medical Report", resetChat = true) {
    showAlert("inputError", "");
    showAlert("inputWarning", "");
    if (!text || !text.trim()) {
      showAlert("inputError", "Please paste your medical report text or upload a file first.");
      return;
    }

    const btn = $("translateBtn");
    const oldHtml = btn.innerHTML;
    btn.disabled = true;
    btn.textContent = "Translating...";

    try {
      const result = await ClearChartAPI.translateReport(text, state.readingLevel);
      state.currentReport = result;
      state.currentTitle = title;
      saveToHistory(title, result);
      renderResults(result, resetChat);
    } catch (err) {
      showAlert("inputError", err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = oldHtml;
    }
  }

  async function handleFileUpload(file) {
    if (!file) return;
    showAlert("inputError", "");
    showAlert("inputWarning", "");
    try {
      showToast(`Reading ${file.name}...`);
      const result = await ClearChartAPI.uploadFile(file, state.readingLevel);
      state.currentReport = result;
      state.currentTitle = file.name.replace(/\.[^.]+$/, "");
      $("reportInput").value = result.raw_text || "";
      $("clearInputBtn").hidden = !$("reportInput").value;
      saveToHistory(state.currentTitle, result);
      renderResults(result, true);
    } catch (err) {
      showAlert("inputError", err.message);
    }
  }

  // ---------- Render Results ----------
  function renderResults(r, resetChat = true) {
    $("inputStage").hidden = true;
    $("resultsStage").hidden = false;
    window.scrollTo({ top: 0, behavior: "smooth" });

    $("printMeta").textContent = `${state.currentTitle} • Generated ${new Date().toLocaleString()} • Educational Summary`;

    // Upload warning
    const uploadNotice = $("uploadNotice");
    if (r.upload_warning) {
      uploadNotice.textContent = r.upload_warning;
      uploadNotice.hidden = false;
    } else {
      uploadNotice.hidden = true;
    }

    // Red flag alert banner
    const rfBanner = $("redFlagBanner");
    if (r.red_flags && r.red_flags.length) {
      rfBanner.hidden = false;
      rfBanner.innerHTML = `
        <h3>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
          Please Review Promptly With Your Doctor
        </h3>
        <ul>
          ${r.red_flags.map((f) => `<li><strong>${escapeHtml(f.title)}:</strong> ${escapeHtml(f.message)}</li>`).join("")}
        </ul>
      `;
    } else {
      rfBanner.hidden = true;
    }

    // Overview card
    const badge = $("urgencyBadge");
    badge.className = `status-badge status-${r.urgency}`;
    badge.textContent = r.urgency_label;

    $("reportTitle").textContent = state.currentTitle;
    $("overviewText").textContent = r.overview;

    const s = r.stats;
    $("readabilityChip").innerHTML = `
      <span>Reading level</span>
      <strong>Grade ${s.original_grade} → Grade ${s.translated_grade}</strong>
    `;

    $("statsRow").innerHTML = `
      <div class="stat-tile"><div class="num">${s.total_labs}</div><div class="lbl">Labs / Vitals Found</div></div>
      <div class="stat-tile ok"><div class="num">${s.normal_labs}</div><div class="lbl">Within Range</div></div>
      <div class="stat-tile warn"><div class="num">${s.abnormal_labs}</div><div class="lbl">Need Discussion</div></div>
      <div class="stat-tile teal"><div class="num">${s.terms_translated}</div><div class="lbl">Medical Terms Decoded</div></div>
    `;

    $("labsTabBadge").textContent = s.total_labs;
    $("termsTabBadge").textContent = s.terms_translated;

    // Tab 1: Plain Summary
    const reassuring = r.reassuring_points || [];
    $("reassuringList").innerHTML = reassuring.length
      ? reassuring.map((p) => `<li>${escapeHtml(p)}</li>`).join("")
      : `<li>Ask your doctor to highlight which parts of your report look healthy and reassuring.</li>`;

    const discuss = r.discuss_points || [];
    $("discussList").innerHTML = discuss.length
      ? discuss.map((p) => `<li>${escapeHtml(p)}</li>`).join("")
      : `<li>No abnormal numbers or urgent items stood out. Review routine follow-up timing with your doctor.</li>`;

    // Medications
    const meds = r.medications || [];
    const medsCard = $("medicationsCard");
    if (meds.length) {
      medsCard.hidden = false;
      $("medicationsList").innerHTML = meds
        .map(
          (m) => `
          <div class="med-item">
            <div class="med-plain">${escapeHtml(m.plain)}</div>
            <div class="med-orig">Original: ${escapeHtml(m.original)}</div>
          </div>`
        )
        .join("");
    } else {
      medsCard.hidden = true;
    }

    // Doctor Visit Checklist
    renderChecklist(r.doctor_questions || []);

    // Tab 2: Labs
    state.labFilter = "all";
    state.labSearch = "";
    $("labSearchInput").value = "";
    document.querySelectorAll("[data-lab-filter]").forEach((c) => c.classList.toggle("active", c.dataset.labFilter === "all"));
    renderLabs();

    // Tab 3: Side-by-Side
    renderCompare(r.sections || []);

    // Tab 4: Glossary Hits
    renderReportTerms(r.glossary_hits || []);

    // Chatbot init
    if (resetChat) {
      state.chatHistory = [];
      const welcome = r.stats.total_labs
        ? `Hi! I've read your report (**${r.stats.total_labs} test results** and **${r.stats.terms_translated} medical terms**). Ask me anything—like *"Which results matter most?"*, *"Should I be worried?"*, or click any underlined medical word.`
        : `Hi! I've translated **${r.stats.terms_translated} medical terms** from your report. Ask me what any line means, for a 3-bullet summary, or for questions to take to your doctor.`;
      $("chatMessages").innerHTML = "";
      appendChatMessage("bot", welcome, []);
      renderSuggestions(defaultChatSuggestions(r));
    }
  }

  function renderChecklist(questions) {
    const wrap = $("questionsChecklist");
    wrap.innerHTML = questions
      .map(
        (q) => `
        <label class="check-item">
          <input type="checkbox" />
          <span>${escapeHtml(q)}</span>
        </label>`
      )
      .join("");
    wrap.querySelectorAll("input[type='checkbox']").forEach((cb) => {
      cb.addEventListener("change", () => cb.closest(".check-item").classList.toggle("checked", cb.checked));
    });
  }

  function renderLabs() {
    const labs = state.currentReport?.labs || [];
    const bar = $("labsSummaryBar");
    if (labs.length) {
      const okCount = labs.filter((l) => l.status === "normal").length;
      const critCount = labs.filter((l) => l.status.startsWith("critical")).length;
      const warnCount = labs.length - okCount - critCount;
      bar.hidden = false;
      bar.innerHTML = `
        <div class="labs-bar-ok" style="width:${(okCount / labs.length) * 100}%" title="${okCount} Normal"></div>
        <div class="labs-bar-warn" style="width:${(warnCount / labs.length) * 100}%" title="${warnCount} High/Low"></div>
        <div class="labs-bar-crit" style="width:${(critCount / labs.length) * 100}%" title="${critCount} Critical"></div>
      `;
    } else {
      bar.hidden = true;
    }

    const q = state.labSearch.toLowerCase();
    const filtered = labs.filter((l) => {
      if (state.labFilter === "normal" && l.status !== "normal") return false;
      if (state.labFilter === "attention" && l.status === "normal") return false;
      if (q && !`${l.name} ${l.raw_name} ${l.category}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const container = $("labsContainer");
    if (!labs.length) {
      container.innerHTML = `<div class="empty-state">No structured lab numbers were found in this report. Try the <strong>Side-by-Side</strong> tab to read the translated clinical narrative.</div>`;
      return;
    }
    if (!filtered.length) {
      container.innerHTML = `<div class="empty-state">No labs match that filter.</div>`;
      return;
    }

    container.innerHTML = filtered
      .map((l, idx) => {
        const markerClass = l.status === "normal" ? "marker-ok" : l.status.startsWith("critical") ? "marker-danger" : "marker-warn";
        const pillText = l.status.replace("_", " ");
        const causesHtml = (l.common_causes || []).length
          ? `<div class="lab-causes">${l.common_causes.map((c) => `<span class="cause-tag">${escapeHtml(c)}</span>`).join("")}</div>`
          : "";
        return `
          <div class="lab-card status-${escapeHtml(l.status)}">
            <div class="lab-top">
              <div>
                <div class="lab-name">${escapeHtml(l.name)}</div>
                <div class="lab-cat">${escapeHtml(l.category)}</div>
              </div>
              <div class="lab-value-group">
                <span class="lab-value">${escapeHtml(l.value_display)}</span>
                <span class="lab-unit">${escapeHtml(l.unit)}</span>
                <span class="lab-pill pill-${escapeHtml(l.status)}">${escapeHtml(pillText)}</span>
              </div>
            </div>
            <div class="gauge-wrap">
              <div class="gauge-track">
                <div class="gauge-marker ${markerClass}" style="left:${l.gauge_pct}%"></div>
              </div>
              <div class="gauge-labels">
                <span>Low</span>
                <span>Typical range: ${escapeHtml(l.ref_display)}</span>
                <span>High</span>
              </div>
            </div>
            <p class="lab-meaning">${escapeHtml(l.meaning)}</p>
            <button class="lab-explain-toggle" type="button" data-extra-id="lab-extra-${idx}">What does this test measure? ▾</button>
            <div class="lab-extra" id="lab-extra-${idx}" hidden>
              <p><strong>Simple guide:</strong> ${escapeHtml(l.explanation)}</p>
              ${causesHtml ? `<p><strong>Common reasons values shift:</strong></p>${causesHtml}` : ""}
              <button class="btn btn-outline btn-sm" style="margin-top:0.6rem" type="button" data-ask-lab="${escapeHtml(l.raw_name)}">Ask Chatbot About ${escapeHtml(l.raw_name)}</button>
            </div>
          </div>
        `;
      })
      .join("");

    container.querySelectorAll(".lab-explain-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const extra = $(btn.dataset.extraId);
        const opening = extra.hidden;
        extra.hidden = !opening;
        btn.textContent = opening ? "Hide details ▴" : "What does this test measure? ▾";
      });
    });

    container.querySelectorAll("[data-ask-lab]").forEach((btn) => {
      btn.addEventListener("click", () => sendChatQuestion(`Explain my ${btn.dataset.askLab} result`));
    });
  }

  function highlightOriginalText(original, highlights) {
    if (!highlights || !highlights.length) return escapeHtml(original);
    let out = "";
    let cursor = 0;
    for (let i = 0; i < highlights.length; i++) {
      const h = highlights[i];
      out += escapeHtml(original.slice(cursor, h.start));
      const catCls = h.category === "Urgent Term" ? "cat-urgent" : h.category === "Reassuring" ? "cat-reassuring" : "";
      out += `<span class="jargon-hl ${catCls}" tabindex="0" role="button" data-term="${escapeHtml(h.term)}" data-plain="${escapeHtml(h.plain)}" data-cat="${escapeHtml(h.category)}" data-detail="${escapeHtml(h.detail)}">${escapeHtml(original.slice(h.start, h.end))}</span>`;
      cursor = h.end;
    }
    out += escapeHtml(original.slice(cursor));
    return out;
  }

  function renderCompare(sections) {
    const wrap = $("compareContainer");
    wrap.innerHTML = sections
      .map(
        (sec) => `
        <div class="compare-section">
          <div class="compare-sec-head">
            <span>${escapeHtml(sec.title)}</span>
            <span class="muted-sm">${sec.highlights?.length || 0} term(s) translated</span>
          </div>
          <div class="compare-cols">
            <div class="compare-col orig"><span class="col-label">Original Clinical Text</span>${highlightOriginalText(sec.original, sec.highlights)}</div>
            <div class="compare-col plain"><span class="col-label">Plain-English Translation</span>${escapeHtml(sec.translated)}</div>
          </div>
        </div>`
      )
      .join("");

    wrap.querySelectorAll(".jargon-hl").forEach((span) => {
      span.addEventListener("click", (e) => showPopover(e.currentTarget));
      span.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showPopover(e.currentTarget); }
      });
    });
  }

  function renderReportTerms(hits) {
    const wrap = $("reportTermsContainer");
    if (!hits.length) {
      wrap.innerHTML = `<div class="empty-state">No complex medical jargon terms were flagged in this text.</div>`;
      return;
    }
    wrap.innerHTML = hits
      .map((h) => {
        const cls = h.category === "Urgent Term" ? "urgent" : h.category === "Reassuring" ? "reassuring" : "";
        return `
          <div class="term-card">
            <span class="badge-cat ${cls}">${escapeHtml(h.category)}</span>
            <h4>${escapeHtml(h.term)}</h4>
            <div class="plain">${escapeHtml(h.plain)}</div>
            <p>${escapeHtml(h.detail)}</p>
            <button class="ask-link" type="button" data-ask-term="${escapeHtml(h.term)}">Ask chatbot →</button>
          </div>`;
      })
      .join("");
    wrap.querySelectorAll("[data-ask-term]").forEach((btn) => {
      btn.addEventListener("click", () => sendChatQuestion(`What does ${btn.dataset.askTerm} mean in my report?`));
    });
  }

  // ---------- Term Popover ----------
  function showPopover(target) {
    const pop = $("termPopover");
    state.popoverTerm = target.dataset.term;
    $("popoverCategory").textContent = target.dataset.cat;
    $("popoverCategory").className =
      "badge-cat " + (target.dataset.cat === "Urgent Term" ? "urgent" : target.dataset.cat === "Reassuring" ? "reassuring" : "");
    $("popoverTerm").textContent = target.dataset.term;
    $("popoverPlain").textContent = `Plain English: ${target.dataset.plain}`;
    $("popoverDetail").textContent = target.dataset.detail;
    pop.hidden = false;

    const rect = target.getBoundingClientRect();
    const popW = pop.offsetWidth || 320;
    const popH = pop.offsetHeight || 200;
    let left = rect.left;
    let top = rect.bottom + 8;
    if (left + popW > window.innerWidth - 12) left = window.innerWidth - popW - 12;
    if (left < 12) left = 12;
    if (top + popH > window.innerHeight - 12) top = Math.max(12, rect.top - popH - 8);
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
  }

  function hidePopover() {
    $("termPopover").hidden = true;
    state.popoverTerm = null;
  }

  // ---------- Interactive FAQ Chatbot ----------
  function defaultChatSuggestions(report) {
    const out = ["Summarize my report in 3 bullet points", "Should I be worried?"];
    const ab = (report?.labs || []).filter((l) => l.status !== "normal");
    if (ab.length) out.push("Explain my abnormal labs");
    out.push("What questions should I ask my doctor?");
    return out.slice(0, 4);
  }

  function renderSuggestions(items) {
    const wrap = $("chatSuggestions");
    wrap.innerHTML = (items || [])
      .map((s) => `<button class="suggest-chip" type="button">${escapeHtml(s)}</button>`)
      .join("");
    wrap.querySelectorAll(".suggest-chip").forEach((btn) => {
      btn.addEventListener("click", () => sendChatQuestion(btn.textContent));
    });
  }

  function appendChatMessage(role, content, citations = []) {
    const box = $("chatMessages");
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    if (role === "bot") {
      div.innerHTML = renderSafeMarkdown(content);
      if (citations && citations.length) {
        const citeHtml = citations.map((c) => escapeHtml(c)).join(" • ");
        div.innerHTML += `<div class="msg-citations"><strong>From your report:</strong> ${citeHtml}</div>`;
      }
      const meta = document.createElement("div");
      meta.className = "msg-meta-row";
      const copyBtn = document.createElement("button");
      copyBtn.className = "msg-copy";
      copyBtn.type = "button";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard?.writeText(content);
        showToast("Copied reply");
      });
      meta.appendChild(copyBtn);
      div.appendChild(meta);
    } else {
      div.textContent = content;
    }
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
  }

  async function sendChatQuestion(rawQ) {
    const q = (rawQ || "").trim();
    if (!q || !state.currentReport) return;

    // Open mobile drawer if on narrow screens
    $("chatPanel").classList.add("mobile-open");

    appendChatMessage("user", q);
    state.chatHistory.push({ role: "user", content: q });
    $("chatInput").value = "";

    const typing = document.createElement("div");
    typing.className = "msg bot";
    typing.innerHTML = `<div class="typing-dots"><span></span><span></span><span></span></div>`;
    $("chatMessages").appendChild(typing);
    $("chatMessages").scrollTop = $("chatMessages").scrollHeight;

    try {
      const reply = await ClearChartAPI.askChatbot({
        question: q,
        report: state.currentReport,
        history: state.chatHistory,
        llmConfig: state.llmConfig,
      });
      typing.remove();
      appendChatMessage("bot", reply.answer, reply.citations || []);
      state.chatHistory.push({ role: "assistant", content: reply.answer });
      if (reply.follow_ups) renderSuggestions(reply.follow_ups);
      if (reply.engine && reply.engine !== "local") {
        $("chatEngineLabel").textContent = `${reply.engine} • Report-Grounded`;
      }
    } catch (err) {
      typing.remove();
      appendChatMessage("bot", `Sorry, I couldn't answer that right now: ${err.message}`, []);
    }
  }

  // ---------- Exports & Read Aloud ----------
  function buildMarkdownExport() {
    const r = state.currentReport;
    if (!r) return "";
    const lines = [
      `# ClearChart — ${state.currentTitle}`,
      `*Generated ${new Date().toLocaleString()} | Educational Translation Only*`,
      "",
      `## Status: ${r.urgency_label}`,
      r.overview,
      "",
      "## What Looks Good",
      ...(r.reassuring_points || []).map((x) => `- ${x}`),
      "",
      "## Worth Discussing With Your Doctor",
      ...(r.discuss_points || []).map((x) => `- ${x}`),
      "",
    ];
    if (r.labs?.length) {
      lines.push("## Parsed Lab Results", "| Test | Value | Typical Range | Status |", "|---|---|---|---|");
      for (const l of r.labs) {
        lines.push(`| ${l.name} | ${l.value_display} ${l.unit} | ${l.ref_display} | ${l.status.replace("_", " ").toUpperCase()} |`);
      }
      lines.push("");
    }
    const qs = Array.from(document.querySelectorAll("#questionsChecklist .check-item span")).map((s) => s.textContent);
    if (qs.length) {
      lines.push("## Questions to Ask Your Doctor", ...qs.map((q) => `- [ ] ${q}`), "");
    }
    lines.push("---", "*Disclaimer: Educational translation only. Does not replace medical advice from a licensed clinician.*");
    return lines.join("\n");
  }

  function toggleReadAloud() {
    if (!("speechSynthesis" in window)) {
      showToast("Read Aloud is not supported in this browser.");
      return;
    }
    const btn = $("readAloudBtn");
    if (state.isSpeaking) {
      window.speechSynthesis.cancel();
      state.isSpeaking = false;
      btn.textContent = "Read Aloud";
      return;
    }
    const r = state.currentReport;
    if (!r) return;
    const text = `${r.urgency_label}. ${r.overview}. ` + (r.discuss_points || []).slice(0, 3).join(". ");
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.96;
    u.onend = () => { state.isSpeaking = false; btn.textContent = "Read Aloud"; };
    state.isSpeaking = true;
    btn.textContent = "Stop Audio";
    window.speechSynthesis.speak(u);
  }

  // ---------- Global Glossary ----------
  async function loadGlobalGlossary() {
    try {
      state.glossaryData = await ClearChartAPI.getGlossary();
      renderGlobalGlossary();
    } catch (err) {
      $("globalGlossaryGrid").innerHTML = `<div class="empty-state">Could not load glossary: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderGlobalGlossary() {
    if (!state.glossaryData) return;
    const q = $("glossarySearch").value.trim().toLowerCase();
    const cards = [];

    if (state.glossaryType !== "labs") {
      for (const t of state.glossaryData.terms) {
        if (q && !`${t.term} ${t.plain} ${t.detail} ${t.category}`.toLowerCase().includes(q)) continue;
        const cls = t.category === "Urgent Term" ? "urgent" : t.category === "Reassuring" ? "reassuring" : "";
        cards.push(`
          <div class="term-card">
            <span class="badge-cat ${cls}">${escapeHtml(t.category)}</span>
            <h4>${escapeHtml(t.term)}</h4>
            <div class="plain">${escapeHtml(t.plain)}</div>
            <p>${escapeHtml(t.detail)}</p>
          </div>`);
      }
    }

    if (state.glossaryType !== "terms") {
      for (const l of state.glossaryData.labs) {
        if (q && !`${l.name} ${l.category} ${l.simple} ${l.standard}`.toLowerCase().includes(q)) continue;
        const range =
          l.low != null && l.high != null ? `${l.low}–${l.high} ${l.unit}`
          : l.high != null ? `≤ ${l.high} ${l.unit}`
          : l.low != null ? `≥ ${l.low} ${l.unit}` : l.unit;
        cards.push(`
          <div class="term-card">
            <span class="badge-cat">Lab • ${escapeHtml(l.category)}</span>
            <h4>${escapeHtml(l.name)}</h4>
            <div class="plain">Typical: ${escapeHtml(range)}</div>
            <p>${escapeHtml(l.standard)}</p>
          </div>`);
      }
    }

    $("globalGlossaryGrid").innerHTML = cards.length
      ? cards.join("")
      : `<div class="empty-state">No glossary entries match "${escapeHtml(q)}".</div>`;
  }

  // ---------- History (localStorage) ----------
  function getHistory() {
    try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); }
    catch (_) { return []; }
  }

  function saveToHistory(title, report) {
    const items = getHistory().filter((x) => x.raw_text !== report.raw_text);
    items.unshift({
      id: Date.now().toString(36),
      title,
      date: new Date().toISOString(),
      urgency: report.urgency,
      urgency_label: report.urgency_label,
      labs: report.stats.total_labs,
      terms: report.stats.terms_translated,
      raw_text: report.raw_text,
    });
    localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, 15)));
    updateHistoryCount();
  }

  function updateHistoryCount() {
    const count = getHistory().length;
    const badge = $("historyCount");
    badge.textContent = count;
    badge.hidden = count === 0;
  }

  function renderHistory() {
    const items = getHistory();
    const wrap = $("historyList");
    if (!items.length) {
      wrap.innerHTML = `<div class="empty-state">No saved reports yet. Translate a report or try a sample to see it saved privately here.</div>`;
      return;
    }
    wrap.innerHTML = items
      .map(
        (it) => `
        <div class="history-item">
          <div>
            <h4>${escapeHtml(it.title)}</h4>
            <div class="history-meta">${new Date(it.date).toLocaleString()} • ${it.labs} labs • ${it.terms} terms decoded • <strong>${escapeHtml(it.urgency_label)}</strong></div>
          </div>
          <div style="display:flex;gap:0.45rem;">
            <button class="btn btn-primary btn-sm" type="button" data-open-hist="${escapeHtml(it.id)}">Open</button>
            <button class="btn btn-outline btn-sm" type="button" data-del-hist="${escapeHtml(it.id)}">Delete</button>
          </div>
        </div>`
      )
      .join("");

    wrap.querySelectorAll("[data-open-hist]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const it = getHistory().find((x) => x.id === btn.dataset.openHist);
        if (!it) return;
        $("reportInput").value = it.raw_text;
        $("clearInputBtn").hidden = false;
        switchView("translator");
        runTranslation(it.raw_text, it.title, true);
      });
    });

    wrap.querySelectorAll("[data-del-hist]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = getHistory().filter((x) => x.id !== btn.dataset.delHist);
        localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
        updateHistoryCount();
        renderHistory();
      });
    });
  }

  // ---------- Settings Modal ----------
  function syncSettingsFields() {
    const p = $("llmProvider").value;
    $("llmExtraFields").hidden = p === "local";
    $("llmUrlGroup").hidden = p !== "ollama";
    $("llmKeyGroup").hidden = !(p === "openai" || p === "gemini");
  }

  function openSettings() {
    $("llmProvider").value = state.llmConfig.provider || "local";
    $("llmBaseUrl").value = state.llmConfig.base_url || "http://localhost:11434";
    $("llmApiKey").value = state.llmConfig.api_key || "";
    $("llmModel").value = state.llmConfig.model || "";
    syncSettingsFields();
    $("settingsModal").hidden = false;
  }

  // ---------- Voice Input (Optional Browser API) ----------
  function initVoiceInput() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    const btn = $("voiceBtn");
    btn.hidden = false;
    btn.addEventListener("click", () => {
      const rec = new SR();
      rec.lang = "en-US";
      rec.interimResults = false;
      btn.classList.add("active");
      showToast("Listening... speak your question");
      rec.onresult = (e) => {
        const transcript = e.results[0][0].transcript;
        $("chatInput").value = transcript;
        sendChatQuestion(transcript);
      };
      rec.onerror = () => showToast("Voice input cancelled or unavailable.");
      rec.onend = () => btn.classList.remove("active");
      rec.start();
    });
  }

  // ---------- Bind Events ----------
  function bindEvents() {
    // Top nav
    $("brandHomeBtn").addEventListener("click", () => {
      switchView("translator");
      $("resultsStage").hidden = true;
      $("inputStage").hidden = false;
    });
    document.querySelectorAll(".nav-tab").forEach((btn) =>
      btn.addEventListener("click", () => switchView(btn.dataset.view))
    );

    // Theme & font size
    $("themeBtn").addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem(THEME_KEY, next);
      updateThemeIcon(next);
    });
    $("fontSizeBtn").addEventListener("click", () => {
      const active = $("fontSizeBtn").classList.toggle("active");
      document.documentElement.style.setProperty("--font-scale", active ? "1.12" : "1");
      localStorage.setItem(FONT_KEY, active ? "1" : "0");
    });

    // Settings
    $("settingsBtn").addEventListener("click", openSettings);
    $("closeSettingsBtn").addEventListener("click", () => { $("settingsModal").hidden = true; });
    $("llmProvider").addEventListener("change", syncSettingsFields);
    $("resetSettingsBtn").addEventListener("click", () => {
      state.llmConfig = { provider: "local", base_url: "http://localhost:11434", api_key: "", model: "" };
      sessionStorage.removeItem(LLM_SESSION_KEY);
      updatePrivacyLabel();
      $("settingsModal").hidden = true;
      showToast("Reset to Local Smart Engine");
    });
    $("saveSettingsBtn").addEventListener("click", () => {
      state.llmConfig = {
        provider: $("llmProvider").value,
        base_url: $("llmBaseUrl").value.trim(),
        api_key: $("llmApiKey").value.trim(),
        model: $("llmModel").value.trim(),
      };
      sessionStorage.setItem(LLM_SESSION_KEY, JSON.stringify(state.llmConfig));
      updatePrivacyLabel();
      $("settingsModal").hidden = true;
      showToast("Settings saved for this session");
    });
    $("settingsModal").addEventListener("click", (e) => {
      if (e.target === $("settingsModal")) $("settingsModal").hidden = true;
    });

    // Input & Upload
    const dz = $("dropzone");
    const fi = $("fileInput");
    dz.addEventListener("click", (e) => { if (e.target !== fi) fi.click(); });
    dz.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fi.click(); }
    });
    $("browseBtn").addEventListener("click", (e) => { e.stopPropagation(); fi.click(); });
    fi.addEventListener("change", () => { if (fi.files[0]) handleFileUpload(fi.files[0]); fi.value = ""; });
    dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      if (e.dataTransfer.files[0]) handleFileUpload(e.dataTransfer.files[0]);
    });

    $("reportInput").addEventListener("input", () => {
      $("clearInputBtn").hidden = !$("reportInput").value.trim();
    });
    $("clearInputBtn").addEventListener("click", () => {
      $("reportInput").value = "";
      $("clearInputBtn").hidden = true;
    });

    document.querySelectorAll("[data-level]").forEach((b) =>
      b.addEventListener("click", () => setReadingLevel(b.dataset.level, false))
    );
    document.querySelectorAll("[data-level-result]").forEach((b) =>
      b.addEventListener("click", () => setReadingLevel(b.dataset.levelResult, true))
    );

    $("translateBtn").addEventListener("click", () => {
      const txt = $("reportInput").value;
      runTranslation(txt, "Your Plain-English Report", true);
    });

    $("newReportBtn").addEventListener("click", () => {
      if (state.isSpeaking) toggleReadAloud();
      $("resultsStage").hidden = true;
      $("inputStage").hidden = false;
      hidePopover();
    });

    // Result tabs
    document.querySelectorAll(".sub-tab").forEach((b) =>
      b.addEventListener("click", () => switchSubTab(b.dataset.tab))
    );

    // Lab filters
    document.querySelectorAll("[data-lab-filter]").forEach((c) => {
      c.addEventListener("click", () => {
        state.labFilter = c.dataset.labFilter;
        document.querySelectorAll("[data-lab-filter]").forEach((x) => x.classList.toggle("active", x === c));
        renderLabs();
      });
    });
    $("labSearchInput").addEventListener("input", (e) => {
      state.labSearch = e.target.value;
      renderLabs();
    });

    // Side-by-side layout toggle
    $("layoutToggleBtn").addEventListener("click", () => {
      const stacked = $("compareContainer").classList.toggle("stacked");
      $("layoutToggleBtn").textContent = stacked ? "Side-by-Side" : "Stack View";
    });

    // Custom doctor question
    $("addQuestionForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const inp = $("customQuestionInput");
      const val = inp.value.trim();
      if (!val) return;
      const lbl = document.createElement("label");
      lbl.className = "check-item";
      lbl.innerHTML = `<input type="checkbox" checked /><span>${escapeHtml(val)}</span>`;
      lbl.classList.add("checked");
      lbl.querySelector("input").addEventListener("change", (ev) => lbl.classList.toggle("checked", ev.target.checked));
      $("questionsChecklist").appendChild(lbl);
      inp.value = "";
      showToast("Added to your doctor checklist");
    });

    // Export actions
    $("readAloudBtn").addEventListener("click", toggleReadAloud);
    $("copySummaryBtn").addEventListener("click", () => {
      navigator.clipboard?.writeText(buildMarkdownExport());
      showToast("Plain-English summary copied!");
    });
    $("downloadBtn").addEventListener("click", () => {
      const blob = new Blob([buildMarkdownExport()], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${state.currentTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-clearchart.md`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("Exported Markdown report");
    });
    $("printBtn").addEventListener("click", () => window.print());

    // Chatbot
    $("chatForm").addEventListener("submit", (e) => {
      e.preventDefault();
      sendChatQuestion($("chatInput").value);
    });
    $("clearChatBtn").addEventListener("click", () => {
      if (!state.currentReport) return;
      state.chatHistory = [];
      $("chatMessages").innerHTML = "";
      appendChatMessage("bot", "Conversation cleared! Ask me anything about your loaded report.", []);
      renderSuggestions(defaultChatSuggestions(state.currentReport));
    });
    $("openChatMobileBtn").addEventListener("click", () => $("chatPanel").classList.add("mobile-open"));
    $("closeChatMobileBtn").addEventListener("click", () => $("chatPanel").classList.remove("mobile-open"));

    // Popover
    $("closePopoverBtn").addEventListener("click", hidePopover);
    $("popoverAskBtn").addEventListener("click", () => {
      const term = state.popoverTerm;
      hidePopover();
      if (term) sendChatQuestion(`What does ${term} mean in my report?`);
    });
    document.addEventListener("click", (e) => {
      const pop = $("termPopover");
      if (!pop.hidden && !pop.contains(e.target) && !e.target.classList.contains("jargon-hl")) {
        hidePopover();
      }
    });

    // Global glossary
    $("glossarySearch").addEventListener("input", renderGlobalGlossary);
    document.querySelectorAll("[data-gtype]").forEach((c) => {
      c.addEventListener("click", () => {
        state.glossaryType = c.dataset.gtype;
        document.querySelectorAll("[data-gtype]").forEach((x) => x.classList.toggle("active", x === c));
        renderGlobalGlossary();
      });
    });

    // Footer navigation links & settings
    document.querySelectorAll(".footer-link[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchView(btn.dataset.nav);
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
    $("footerSettingsBtn")?.addEventListener("click", openSettings);

    // History clear
    $("clearHistoryBtn").addEventListener("click", () => {
      localStorage.removeItem(HISTORY_KEY);
      updateHistoryCount();
      renderHistory();
      showToast("Saved history cleared");
    });
  }

  // ---------- Init ----------
  initPreferences();
  bindEvents();
  initVoiceInput();
  updateHistoryCount();
  loadSamples();
})();
