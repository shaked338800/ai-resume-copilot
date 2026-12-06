// Translation consistency check (no dependencies): `npm run i18n:check`.
//
// Fails when, compared with the English catalog, a language:
//   - is missing a key or has an extra one,
//   - uses plural forms for a message without {count} in English, or has
//     plural forms without "other" (a language may use plural forms where
//     English needs only one string, and the reverse),
//   - has different {placeholders} or <tag> markup, or an empty message.
// Also checks that every literal t("key") in src/ exists, and that the
// early-direction script in index.html lists the same languages.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { CATALOGS } from "../src/i18n/core.js";
import { LANGUAGES } from "../src/i18n/languages.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const errors = [];
const fail = (message) => errors.push(message);

function flatten(node, prefix = "", out = new Map()) {
  for (const [key, value] of Object.entries(node)) {
    const path = prefix ? `${prefix}.${key}` : key;
    const isPlural = value && typeof value === "object" && "other" in value;
    if (typeof value === "string" || isPlural) out.set(path, value);
    else if (value && typeof value === "object") flatten(value, path, out);
    else out.set(path, value);
  }
  return out;
}

const tokens = (text, pattern) => [...String(text).matchAll(pattern)].map((m) => m[0]).sort();
const PLACEHOLDER = /\{\w+\}/g;
const TAG = /<\/?\w+>/g;

function forms(value) {
  return typeof value === "string" ? [value] : Object.values(value ?? {});
}

// Placeholders other than {count}: plural forms may leave {count} out
// ("Copied one bullet").
function placeholders(value) {
  const all = new Set(forms(value).flatMap((form) => tokens(form, PLACEHOLDER)));
  all.delete("{count}");
  return [...all].sort().join(" ");
}

const hasCount = (value) => forms(value).some((form) => form.includes("{count}"));

const english = flatten(CATALOGS.en);

const codes = LANGUAGES.map((l) => l.code);
if (codes.join() !== Object.keys(CATALOGS).join()) {
  fail(`languages.js (${codes}) and CATALOGS (${Object.keys(CATALOGS)}) list different languages`);
}

for (const [code, catalog] of Object.entries(CATALOGS)) {
  const messages = flatten(catalog);
  for (const key of english.keys()) if (!messages.has(key)) fail(`${code}: missing "${key}"`);
  for (const [key, value] of messages) {
    if (!english.has(key)) {
      fail(`${code}: extra key "${key}"`);
      continue;
    }
    const reference = english.get(key);
    if (typeof value !== "string" && (value === null || typeof value !== "object")) {
      fail(`${code}: "${key}" must be a string or plural forms`);
      continue;
    }
    if (typeof value === "object" && typeof value.other !== "string") fail(`${code}: "${key}" has no "other" form`);
    if (typeof value === "object" && !hasCount(reference)) {
      fail(`${code}: "${key}" uses plural forms, but the English message has no {count}`);
    }
    if (typeof value === "object" && !hasCount(value)) {
      // At least the general form should show the number.
      fail(`${code}: "${key}" plural forms never use {count}`);
    }
    if (hasCount(reference) && typeof value === "string" && !value.includes("{count}")) {
      fail(`${code}: "${key}" drops {count}`);
    }
    if (forms(value).some((form) => typeof form !== "string" || !form.trim())) fail(`${code}: "${key}" is empty`);
    if (placeholders(value) !== placeholders(reference)) {
      fail(`${code}: "${key}" placeholders [${placeholders(value)}] differ from English [${placeholders(reference)}]`);
    }
    const markup = (v) => [...new Set(forms(v).flatMap((form) => tokens(form, TAG)))].sort().join(" ");
    if (markup(value) !== markup(reference)) fail(`${code}: "${key}" markup differs from English`);
  }
}

// Literal keys used in source files must exist.
function sourceFiles(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "messages" ? [] : sourceFiles(path);
    return /\.(jsx?|mjs)$/.test(name) ? [path] : [];
  });
}
let used = 0;
for (const file of sourceFiles(join(root, "src"))) {
  const text = readFileSync(file, "utf8");
  for (const match of text.matchAll(/\bt\(\s*["']([\w.]+)["']/g)) {
    used += 1;
    if (!english.has(match[1])) fail(`${file.slice(root.length + 1)}: unknown key "${match[1]}"`);
  }
}

// index.html sets lang/dir before the app loads; its list must match.
const html = readFileSync(join(root, "index.html"), "utf8");
const listed = html.match(/var languages = (\{[^}]*\})/);
if (!listed) fail("index.html: early-direction script not found");
else {
  const early = JSON.parse(listed[1]);
  const expected = Object.fromEntries(LANGUAGES.map((l) => [l.code, l.dir]));
  if (JSON.stringify(early) !== JSON.stringify(expected)) {
    fail(`index.html: early-direction languages ${listed[1]} don't match languages.js ${JSON.stringify(expected)}`);
  }
}

if (errors.length) {
  console.error(`i18n check failed (${errors.length}):\n- ${errors.join("\n- ")}`);
  process.exit(1);
}
console.log(
  `i18n check passed: ${codes.length} languages, ${english.size} keys each, ${used} literal key uses in src/ verified.`,
);
