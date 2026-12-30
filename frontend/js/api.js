/**
 * ClearChart REST API client
 */
window.ClearChartAPI = {
  async getSamples() {
    const res = await fetch("/api/samples");
    if (!res.ok) throw new Error("Failed to load sample reports.");
    return res.json();
  },

  async translateReport(text, readingLevel = "simple") {
    const res = await fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, reading_level: readingLevel }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Translation failed.");
    return data;
  },

  async uploadFile(file, readingLevel = "simple") {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("reading_level", readingLevel);
    const res = await fetch("/api/upload", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Upload failed.");
    return data;
  },

  async askChatbot({ question, report, history, llmConfig }) {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        report,
        history,
        llm_config: llmConfig,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Chatbot request failed.");
    return data;
  },

  async getGlossary() {
    const res = await fetch("/api/glossary");
    if (!res.ok) throw new Error("Failed to load glossary.");
    return res.json();
  },
};
