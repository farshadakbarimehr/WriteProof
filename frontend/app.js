"use strict";

const form = document.querySelector("#correction-form");
const text = document.querySelector("#text");
const count = document.querySelector("#count");
const submitButton = document.querySelector("#submit");
const statusBox = document.querySelector("#status");
const scoresBox = document.querySelector("#scores");
const feedbackBox = document.querySelector("#feedback");
const errorsBox = document.querySelector("#errors");
const adminKeyInput = document.querySelector("#api-key");
const adminKeySection = document.querySelector("#admin-key-section");
const correctedSection = document.querySelector("#corrected-section");
const resultsCard = document.querySelector(".results-card");
const correctedText = document.querySelector("#corrected-text");
const applyButton = document.querySelector("#apply-corrections");
const copyFeedbackButton = document.querySelector("#copy-feedback");
const copyCorrectedButton = document.querySelector("#copy-corrected");
const exportPdfButton = document.querySelector("#export-pdf");
const exportDocxButton = document.querySelector("#export-docx");
const textLanguageInput = document.querySelector("#language");
const nativeLanguageInput = document.querySelector("#native-language");
let desktopSession = false;
let latestResult = null;
let latestArchiveId = null;
let correctedOutput = "";

const scoreKeys = {
  grammar_score: "grammarScore",
  vocabulary_score: "vocabularyScore",
  structure_score: "structureScore",
  coherence_score: "coherenceScore",
  overall_score: "overallScore",
};

adminKeyInput.value = sessionStorage.getItem("wfa_admin_key") || "";

text.addEventListener("input", () => {
  count.textContent = String(text.value.length);
  applyDirection();
});

function languageDirection(language) {
  return language === "fa" ? "rtl" : "ltr";
}

function containsRightToLeft(value) {
  return /[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]/u.test(value);
}

function textDirection(value, fallbackLanguage) {
  return containsRightToLeft(value) ? "rtl" : languageDirection(fallbackLanguage);
}

function setTextDirection(element, language) {
  element.dir = textDirection(element.value || element.textContent || "", language);
  element.lang = language;
}

function applyDirection() {
  setTextDirection(text, textLanguageInput.value);
  setTextDirection(correctedText, textLanguageInput.value);
  setTextDirection(feedbackBox, nativeLanguageInput.value);
  errorsBox.dir = languageDirection(nativeLanguageInput.value);
}

textLanguageInput.addEventListener("change", applyDirection);
nativeLanguageInput.addEventListener("change", applyDirection);

function setStatus(message, isError = false) {
  statusBox.textContent = message;
  statusBox.classList.toggle("error", isError);
}

function clearResults() {
  scoresBox.replaceChildren();
  scoresBox.hidden = true;
  feedbackBox.replaceChildren();
  errorsBox.replaceChildren();
  correctedSection.hidden = true;
  resultsCard.classList.remove("has-correction");
  correctedText.value = "";
  applyButton.hidden = true;
  copyFeedbackButton.hidden = true;
  latestResult = null;
  latestArchiveId = null;
  correctedOutput = "";
}

function showResult(result) {
  latestResult = result;
  applyDirection();
  scoresBox.hidden = false;
  for (const [key, labelKey] of Object.entries(scoreKeys)) {
    const card = document.createElement("div");
    card.className = "score";
    const value = document.createElement("strong");
    value.textContent = String(result.scores[key]);
    card.append(document.createTextNode(t(labelKey)), value);
    scoresBox.append(card);
  }

  feedbackBox.textContent = result.feedback;
  for (const error of result.errors) {
    const item = document.createElement("li");
    const original = document.createElement("span");
    original.dir = "auto";
    original.textContent = error.original;
    const suggestion = document.createElement("span");
    suggestion.dir = "auto";
    suggestion.textContent = error.suggestion;
    const explanation = document.createElement("span");
    explanation.textContent = error.explanation;
    item.append(original, " ← ", suggestion, " — ", explanation);
    item.dir = textDirection(error.explanation, nativeLanguageInput.value);
    item.lang = nativeLanguageInput.value;
    errorsBox.append(item);
  }
  copyFeedbackButton.hidden = false;
  applyButton.hidden = result.errors.length === 0;
}

function authHeaders(includeContentType = false) {
  const headers = {};
  if (includeContentType) {
    headers["Content-Type"] = "application/json";
  }
  const apiKey = adminKeyInput.value.trim();
  if (!desktopSession && apiKey) {
    headers["X-API-Key"] = apiKey;
  }
  return headers;
}

async function fetchSettings() {
  const apiKey = adminKeyInput.value.trim();
  let response = await fetch("/v1/settings");
  if (response.ok) {
    desktopSession = true;
    adminKeySection.hidden = true;
    return response;
  }
  if (apiKey) {
    response = await fetch("/v1/settings", {
      headers: {"X-API-Key": apiKey},
    });
  }
  return response;
}

async function loadPreferences() {
  try {
    const response = await fetchSettings();
    if (!response.ok) {
      return;
    }
    const settings = await response.json();
    nativeLanguageInput.value = settings.native_language;
    setUiLanguage(settings.ui_language);
    applyDirection();
  } catch {
    // The analysis form remains usable if settings cannot be loaded.
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearResults();
  const apiKey = adminKeyInput.value.trim();
  if (!desktopSession && !apiKey) {
    setStatus(t("adminKeyRequired"), true);
    return;
  }
  submitButton.disabled = true;
  if (apiKey) {
    sessionStorage.setItem("wfa_admin_key", apiKey);
  }
  setStatus(t("analyzing"));

  try {
    const response = await fetch("/v1/correct", {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({
        text: text.value,
        language: document.querySelector("#language").value,
        native_language: document.querySelector("#native-language").value,
        mode: document.querySelector("#mode").value,
      }),
    });
    const body = await response.json();
    if (!response.ok) {
      const suffix = body.correlation_id ? ` (${t("reference")}: ${body.correlation_id})` : "";
      throw new Error(t("requestFailed") + suffix);
    }
    showResult(body);
    latestArchiveId = body.archive_id;
    setStatus(t("analysisComplete"));
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  } finally {
    submitButton.disabled = false;
  }
});

async function copyValue(value, message) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
  } else {
    const helper = document.createElement("textarea");
    helper.value = value;
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.append(helper);
    helper.select();
    if (!document.execCommand("copy")) {
      helper.remove();
      throw new Error("copy failed");
    }
    helper.remove();
  }
  setStatus(message);
}

copyFeedbackButton.addEventListener("click", async () => {
  if (!latestResult) return;
  const report = [
    latestResult.feedback,
    ...latestResult.errors.map(
      (error) => `${error.original} → ${error.suggestion} — ${error.explanation}`,
    ),
  ].join("\n");
  try {
    await copyValue(report, t("copied"));
  } catch {
    setStatus(t("copyFailed"), true);
  }
});

copyCorrectedButton.addEventListener("click", async () => {
  try {
    await copyValue(correctedText.value, t("copied"));
  } catch {
    setStatus(t("copyFailed"), true);
  }
});

applyButton.addEventListener("click", async () => {
  applyButton.disabled = true;
  setStatus(t("correcting"));
  try {
    const response = await fetch("/v1/correct-text", {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({
        text: text.value,
        language: document.querySelector("#language").value,
        archive_id: latestArchiveId,
      }),
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(t("requestFailed"));
    }
    correctedOutput = body.corrected_text;
    latestArchiveId = body.archive_id;
    correctedText.value = correctedOutput;
    setTextDirection(correctedText, textLanguageInput.value);
    correctedSection.hidden = false;
    resultsCard.classList.add("has-correction");
    setStatus(t("correctionComplete"));
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  } finally {
    applyButton.disabled = false;
  }
});

async function exportDocument(type) {
  if (!correctedOutput) return;
  const button = type === "pdf" ? exportPdfButton : exportDocxButton;
  button.disabled = true;
  try {
    const response = await fetch(`/v1/export/${type}`, {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({corrected_text: correctedOutput}),
    });
    if (!response.ok) {
      throw new Error(t("exportFailed"));
    }
    const blob = await response.blob();
    const filename = `corrected-text.${type}`;
    if (window.pywebview?.api?.save_file) {
      const bytes = new Uint8Array(await blob.arrayBuffer());
      let binary = "";
      for (const byte of bytes) binary += String.fromCharCode(byte);
      const saved = await window.pywebview.api.save_file(
        filename,
        btoa(binary),
      );
      setStatus(saved ? t("savedFile") : t("saveCancelled"));
      return;
    }
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("exportFailed"), true);
  } finally {
    button.disabled = false;
  }
}

exportPdfButton.addEventListener("click", () => exportDocument("pdf"));
exportDocxButton.addEventListener("click", () => exportDocument("docx"));

function restoreArchiveDraft() {
  const raw = sessionStorage.getItem("wfa_archive_restore");
  if (!raw) return;
  sessionStorage.removeItem("wfa_archive_restore");
  try {
    const archive = JSON.parse(raw);
    text.value = archive.source_text;
    count.textContent = String(text.value.length);
    textLanguageInput.value = archive.language;
    nativeLanguageInput.value = archive.native_language;
    document.querySelector("#mode").value = archive.mode;
    latestArchiveId = archive.id;
    if (archive.analysis) showResult(archive.analysis);
    if (archive.corrected_text) {
      correctedOutput = archive.corrected_text;
      correctedText.value = correctedOutput;
      correctedSection.hidden = false;
      resultsCard.classList.add("has-correction");
    }
    applyDirection();
    setStatus(t("archiveRestored"));
  } catch {
    setStatus(t("archiveLoadFailed"), true);
  }
}

setUiLanguage("en");
applyDirection();
restoreArchiveDraft();
loadPreferences();

