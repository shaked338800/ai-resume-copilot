// The interface languages. To add one: create messages/<code>.js with the
// same keys as messages/en.js, register it here and in CATALOGS (core.js),
// add it to the early-direction script in index.html, and run
// `npm run i18n:check`.
//
// locale: number and plural formatting. dateLocale: dates in the PDF report
// (English reports keep their existing "6 December 2026" style).
export const LANGUAGES = [
  { code: "en", nativeName: "English", short: "EN", dir: "ltr", locale: "en-US", dateLocale: "en-GB" },
  { code: "he", nativeName: "עברית", short: "עב", dir: "rtl", locale: "he-IL", dateLocale: "he-IL" },
  { code: "es", nativeName: "Español", short: "ES", dir: "ltr", locale: "es-ES", dateLocale: "es-ES" },
];

export const DEFAULT_LANGUAGE = "en";

export function languageInfo(code) {
  return LANGUAGES.find((language) => language.code === code) ?? LANGUAGES[0];
}
