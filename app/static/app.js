const LANGUAGES = [
  { code: "hi", label: "Hindi" },
  { code: "mr", label: "Marathi" },
  { code: "gu", label: "Gujarati" },
  { code: "es", label: "Spanish" },
  { code: "fr", label: "French" },
  { code: "de", label: "German" },
  { code: "ja", label: "Japanese" },
  { code: "ar", label: "Arabic" },
];

const sourceText = document.getElementById("source-text");
const charCount = document.getElementById("char-count");
const languagesEl = document.getElementById("languages");
const translateBtn = document.getElementById("translate-btn");
const downloadBtn = document.getElementById("download-btn");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");
const resultsList = document.getElementById("results-list");

const labelsByCode = Object.fromEntries(LANGUAGES.map((lang) => [lang.code, lang.label]));

let lastResponse = null;

function renderLanguages() {
  languagesEl.innerHTML = LANGUAGES.map(
    (lang, index) => `
      <label>
        <input type="checkbox" name="lang" value="${lang.code}" ${index < 3 ? "checked" : ""} />
        ${lang.label}
      </label>
    `
  ).join("");
}

function updateCount() {
  charCount.textContent = `${sourceText.value.length} / 500`;
}

function selectedLanguages() {
  return [...document.querySelectorAll('input[name="lang"]:checked')].map((el) => el.value);
}

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
}

function renderResults(translations) {
  resultsList.innerHTML = Object.entries(translations)
    .map(
      ([code, text]) => `
        <article class="result-item">
          <p class="result-lang">${labelsByCode[code] || code} (${code})</p>
          <p class="result-text">${escapeHtml(text)}</p>
        </article>
      `
    )
    .join("");
  resultsEl.hidden = false;
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function downloadJson() {
  if (!lastResponse) {
    setStatus("No translation to download yet.", true);
    return;
  }

  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const blob = new Blob([JSON.stringify(lastResponse, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `translation-${stamp}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  setStatus("JSON file downloaded.");
}

async function translate() {
  const text = sourceText.value.trim();
  const targetLanguages = selectedLanguages();

  if (!text) {
    setStatus("Enter some English text first.", true);
    return;
  }
  if (!targetLanguages.length) {
    setStatus("Select at least one target language.", true);
    return;
  }

  translateBtn.disabled = true;
  setStatus("Translating…");
  resultsEl.hidden = true;
  lastResponse = null;

  try {
    const response = await fetch("/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, target_languages: targetLanguages }),
    });

    const data = await response.json();
    if (!response.ok) {
      const message =
        data.detail ||
        (Array.isArray(data.errors) && data.errors[0]?.message) ||
        "Translation failed.";
      throw new Error(typeof message === "string" ? message : "Translation failed.");
    }

    lastResponse = {
      text,
      source_language: data.source_language || "en",
      translations: data.translations || {},
    };

    renderResults(lastResponse.translations);
    setStatus("Done. You can download the JSON file.");
  } catch (error) {
    setStatus(error.message || "Translation failed.", true);
  } finally {
    translateBtn.disabled = false;
  }
}

renderLanguages();
updateCount();
sourceText.addEventListener("input", updateCount);
translateBtn.addEventListener("click", translate);
downloadBtn.addEventListener("click", downloadJson);
sourceText.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    translate();
  }
});
