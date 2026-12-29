"use strict";

const PROVIDER_URLS = {
  gapgpt: "https://api.gapgpt.ir/v1",
  openai: "https://api.openai.com/v1",
};

const MODELS = {
  gapgpt: [
    "gpt-4o",
    "gpt-6-luna",
    "gpt-6.1-terra",
    "gpt-6.2-sol",
    "claude-haiku-5-5",
    "claude-sonnet-5-6",
    "claude-opus-5-6",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-pro-preview",
    "deepseek-v4.1-flash",
    "deepseek-v4-pro",
    "gapgpt-gemma-26b-a4b",
    "gapgpt/deepseek-v4.1-flash",
  ],
  openai: ["gpt-4o", "gpt-4o-mini", "gpt-4.1"],
};

const form = document.querySelector("#settings-form");
const adminKeyInput = document.querySelector("#admin-key");
const adminKeySection = document.querySelector("#admin-key-section");
const providerInput = document.querySelector("#provider");
const apiKeyInput = document.querySelector("#llm-api-key");
const keyHint = document.querySelector("#key-hint");
const modelInput = document.querySelector("#model");
const modelSelect = document.querySelector("#model-select");
const baseUrlInput = document.querySelector("#base-url");
const uiLanguageInput = document.querySelector("#ui-language");
const nativeLanguageInput = document.querySelector("#native-language");
const loadButton = document.querySelector("#load-settings");
const testButton = document.querySelector("#test-connection");
const statusBox = document.querySelector("#settings-status");

let storedKeyMask = "";
let desktopSession = false;
adminKeyInput.value = sessionStorage.getItem("wfa_admin_key") || "";

function setStatus(message, isError = false) {
  statusBox.textContent = message;
  statusBox.classList.toggle("error", isError);
}

function authHeaders(includeContentType = false) {
  const headers = {};
  if (includeContentType) {
    headers["Content-Type"] = "application/json";
  }
  if (desktopSession) {
    return headers;
  }
  const key = adminKeyInput.value.trim();
  if (!key) {
    throw new Error(t("adminKeyRequired"));
  }
  sessionStorage.setItem("wfa_admin_key", key);
  headers["X-API-Key"] = key;
  return headers;
}

function updateModelOptions() {
  modelSelect.replaceChildren();
  const currentValue = modelInput.value.trim();
  for (const model of MODELS[providerInput.value]) {
    const option = document.createElement("option");
    option.value = model;
    option.textContent = model;
    modelSelect.append(option);
  }
  const customOption = document.createElement("option");
  customOption.value = "custom";
  customOption.textContent = t("customModel");
  modelSelect.append(customOption);
  modelSelect.value = MODELS[providerInput.value].includes(currentValue)
    ? currentValue
    : "custom";
  modelInput.hidden = modelSelect.value !== "custom";
}

function applyProviderPreset() {
  baseUrlInput.value = PROVIDER_URLS[providerInput.value];
  updateModelOptions();
  if (!MODELS[providerInput.value].includes(modelInput.value)) {
    modelInput.value = MODELS[providerInput.value][0];
    modelSelect.value = modelInput.value;
    modelInput.hidden = true;
  }
}

modelSelect.addEventListener("change", () => {
  const isCustom = modelSelect.value === "custom";
  modelInput.hidden = !isCustom;
  if (!isCustom) {
    modelInput.value = modelSelect.value;
  } else {
    modelInput.focus();
    modelInput.select();
  }
});

function payload() {
  return {
    llm_provider: providerInput.value,
    llm_api_key: apiKeyInput.value.trim() || storedKeyMask,
    llm_model: modelInput.value.trim(),
    llm_base_url: baseUrlInput.value.trim(),
    ui_language: uiLanguageInput.value,
    native_language: nativeLanguageInput.value,
  };
}

function applySettings(body) {
  providerInput.value = body.llm_provider;
  modelInput.value = body.llm_model;
  baseUrlInput.value = body.llm_base_url;
  uiLanguageInput.value = body.ui_language;
  nativeLanguageInput.value = body.native_language;
  storedKeyMask = body.llm_api_key;
  apiKeyInput.value = "";
  apiKeyInput.placeholder = storedKeyMask;
  keyHint.textContent = storedKeyMask ? t("keyHint") : "";
  updateModelOptions();
  setUiLanguage(body.ui_language);
}

async function loadSettings() {
  setStatus(t("loading"));
  try {
    const response = await fetch("/v1/settings", {
      headers: desktopSession ? {} : authHeaders(),
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(t("requestFailed"));
    }
    applySettings(body);
    setStatus(t("settingsLoaded"));
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  }
}

async function saveSettings() {
  const response = await fetch("/v1/settings", {
    method: "PUT",
    headers: authHeaders(true),
    body: JSON.stringify(payload()),
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(t("requestFailed"));
  }
  storedKeyMask = body.llm_api_key;
  apiKeyInput.value = "";
  apiKeyInput.placeholder = storedKeyMask;
  return body;
}

providerInput.addEventListener("change", applyProviderPreset);
uiLanguageInput.addEventListener("change", () => {
  setUiLanguage(uiLanguageInput.value);
});
loadButton.addEventListener("click", loadSettings);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const saveButton = document.querySelector("#save-settings");
  saveButton.disabled = true;
  try {
    await saveSettings();
    setStatus(t("settingsSaved"));
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  } finally {
    saveButton.disabled = false;
  }
});

testButton.addEventListener("click", async () => {
  testButton.disabled = true;
  setStatus(t("testing"));
  try {
    await saveSettings();
    const response = await fetch("/v1/settings/test", {
      method: "POST",
      headers: authHeaders(),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(t("connectionError"));
    }
    setStatus(result.ok ? t("connectionOk") : t("connectionError"), !result.ok);
  } catch (error) {
    setStatus(error instanceof Error ? error.message : t("connectionFailed"), true);
  } finally {
    testButton.disabled = false;
  }
});

setUiLanguage("en");
updateModelOptions();

async function initializeSettings() {
  const response = await fetch("/v1/settings");
  if (response.ok) {
    desktopSession = true;
    adminKeySection.hidden = true;
    applySettings(await response.json());
    setStatus(t("settingsLoaded"));
  } else if (adminKeyInput.value) {
    loadSettings();
  }
}

initializeSettings();

