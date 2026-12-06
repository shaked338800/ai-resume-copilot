import { createContext, useContext } from "react";
import { createTranslator } from "./core.js";
import { DEFAULT_LANGUAGE } from "./languages.js";

export const I18nContext = createContext({
  ...createTranslator(DEFAULT_LANGUAGE),
  setLanguage: () => {},
});

// { t, lang, dir, locale, dateLocale, formatNumber, setLanguage }
export function useI18n() {
  return useContext(I18nContext);
}
