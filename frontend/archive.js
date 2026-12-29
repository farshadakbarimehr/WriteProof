"use strict";

const adminKeyInput = document.querySelector("#archive-admin-key");
const adminKeySection = document.querySelector("#admin-key-section");
const listBox = document.querySelector("#archive-list");
const emptyMessage = document.querySelector("#archive-empty");
const detailBox = document.querySelector("#archive-detail");
const restoreButton = document.querySelector("#restore-archive");
const statusBox = document.querySelector("#archive-status");
let desktopSession = false;
let selectedArchive = null;

adminKeyInput.value = sessionStorage.getItem("wfa_admin_key") || "";

function setStatus(message, isError = false) {
  statusBox.textContent = message;
  statusBox.classList.toggle("error", isError);
}

function authHeaders() {
  if (desktopSession) return {};
  const key = adminKeyInput.value.trim();
  if (!key) throw new Error(t("adminKeyRequired"));
  sessionStorage.setItem("wfa_admin_key", key);
  return {"X-API-Key": key};
}

function hasPersian(value) {
  return /[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]/u.test(value);
}

function directionFor(value, language) {
  return hasPersian(value) || language === "fa" ? "rtl" : "ltr";
}

function renderItem(entry) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "archive-item secondary";
  const date = new Date(entry.updated_at);
  const preview = document.createElement("span");
  preview.className = "archive-preview";
  preview.textContent = entry.preview;
  preview.dir = directionFor(entry.preview, entry.language);
  const meta = document.createElement("small");
  const state = entry.has_correction ? t("corrected") : t("analyzed");
  const locale = currentUiLanguage === "fa" ? "fa-IR" : "en-US";
  meta.textContent = `${date.toLocaleString(locale)} · ${state}`;
  button.append(preview, meta);
  button.addEventListener("click", () => loadDetail(entry.id));
  return button;
}

async function loadArchive() {
  try {
    let response = await fetch("/v1/archive");
    if (response.ok) {
      desktopSession = true;
      adminKeySection.hidden = true;
    } else {
      response = await fetch("/v1/archive", {headers: authHeaders()});
    }
    if (!response.ok) throw new Error(t("requestFailed"));
    const entries = await response.json();
    listBox.replaceChildren();
    emptyMessage.hidden = entries.length > 0;
    for (const entry of entries) listBox.append(renderItem(entry));
    setStatus("");
    if (entries.length) loadDetail(entries[0].id);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  }
}

async function loadDetail(id) {
  try {
    const response = await fetch(`/v1/archive/${id}`, {
      headers: desktopSession ? {} : authHeaders(),
    });
    if (!response.ok) throw new Error(t("requestFailed"));
    selectedArchive = await response.json();
    detailBox.replaceChildren();
    const source = document.createElement("div");
    source.className = "archive-text";
    source.textContent = selectedArchive.source_text;
    source.dir = directionFor(selectedArchive.source_text, selectedArchive.language);
    source.lang = selectedArchive.language;
    detailBox.append(source);
    if (selectedArchive.corrected_text) {
      const heading = document.createElement("h3");
      heading.textContent = t("correctedText");
      const corrected = document.createElement("div");
      corrected.className = "archive-text";
      corrected.textContent = selectedArchive.corrected_text;
      corrected.dir = directionFor(
        selectedArchive.corrected_text,
        selectedArchive.language,
      );
      corrected.lang = selectedArchive.language;
      detailBox.append(heading, corrected);
    }
    if (selectedArchive.analysis?.feedback) {
      const feedback = document.createElement("div");
      feedback.className = "archive-feedback";
      feedback.textContent = selectedArchive.analysis.feedback;
      feedback.dir = directionFor(
        selectedArchive.analysis.feedback,
        selectedArchive.native_language,
      );
      detailBox.append(feedback);
    }
    restoreButton.hidden = false;
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  }
}

document.querySelector("#load-archive").addEventListener("click", loadArchive);
restoreButton.addEventListener("click", () => {
  if (!selectedArchive) return;
  sessionStorage.setItem("wfa_archive_restore", JSON.stringify(selectedArchive));
  window.location.href = "/";
});

setUiLanguage("en");

async function initializeArchive() {
  try {
    let response = await fetch("/v1/settings");
    if (!response.ok && adminKeyInput.value) {
      response = await fetch("/v1/settings", {headers: authHeaders()});
    }
    if (response.ok) {
      desktopSession = true;
      adminKeySection.hidden = true;
      const settings = await response.json();
      setUiLanguage(settings.ui_language);
    }
  } catch {
    setUiLanguage("en");
  }
  await loadArchive();
}

initializeArchive();

