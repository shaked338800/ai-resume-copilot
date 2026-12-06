// Framework-free translation core, shared by the React provider and the PDF
// report. Catalogs are small, so all of them ship in the main bundle.
import { DEFAULT_LANGUAGE, LANGUAGES, languageInfo } from "./languages.js";
import en from "./messages/en.js";
import he from "./messages/he.js";
import es from "./messages/es.js";

export const CATALOGS = { en, he, es };

export const STORAGE_KEY = "arc.lang";

export function isSupported(code) {
  return typeof code === "string" && Object.hasOwn(CATALOGS, code) && LANGUAGES.some((l) => l.code === code);
}

// localStorage can be missing, blocked (privacy modes, sandboxed frames) or
// hold anything at all; every failure falls back to the default language.
export function readStoredLanguage() {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return isSupported(value) ? value : null;
  } catch {
    return null;
  }
}

export function storeLanguage(code) {
  try {
    window.localStorage.setItem(STORAGE_KEY, code);
  } catch {
    // Not persisted; the choice still applies for this visit.
  }
}

export function initialLanguage() {
  return readStoredLanguage() ?? DEFAULT_LANGUAGE;
}

function lookup(catalog, key) {
  let node = catalog;
  for (const part of key.split(".")) {
    if (node == null || typeof node !== "object" || !Object.hasOwn(node, part)) return undefined;
    node = node[part];
  }
  return node;
}

const PLACEHOLDER = /\{(\w+)\}/g;

// Returns a translator for one language:
//   t("form.removeFile", { name })              -> string
//   t("actions.copiedAll", { count: 3 })        -> plural form via Intl.PluralRules
// Numbers passed as parameters are formatted for the language. A key missing
// from a catalog falls back to English (and warns in development).
export function createTranslator(code) {
  const info = languageInfo(code);
  const catalog = CATALOGS[info.code];
  const plural = new Intl.PluralRules(info.locale);
  const numbers = new Intl.NumberFormat(info.locale);

  const formatValue = (value) => (typeof value === "number" ? numbers.format(value) : String(value ?? ""));

  function t(key, params = {}) {
    let message = lookup(catalog, key);
    if (message === undefined) {
      message = lookup(en, key);
      if (import.meta.env?.DEV) console.warn(`[i18n] Missing "${key}" in ${info.code}`);
    }
    if (message && typeof message === "object") {
      message = message[plural.select(Number(params.count) || 0)] ?? message.other;
    }
    if (typeof message !== "string") return key;
    return message.replace(PLACEHOLDER, (match, name) => (name in params ? formatValue(params[name]) : match));
  }

  return {
    t,
    lang: info.code,
    dir: info.dir,
    locale: info.locale,
    dateLocale: info.dateLocale,
    formatNumber: (value, options) => new Intl.NumberFormat(info.locale, options).format(value),
  };
}

// Splits a message with simple <tag>…</tag> markup (no nesting, no
// attributes) into [{ text, tag }] parts, so word order can differ between
// languages while the markup stays in the catalog: "See how <accent>…</accent>".
export function splitTags(message) {
  const parts = [];
  const pattern = /<(\w+)>(.*?)<\/\1>/g;
  let last = 0;
  for (const match of message.matchAll(pattern)) {
    if (match.index > last) parts.push({ text: message.slice(last, match.index), tag: null });
    parts.push({ text: match[2], tag: match[1] });
    last = match.index + match[0].length;
  }
  if (last < message.length) parts.push({ text: message.slice(last), tag: null });
  return parts;
}
