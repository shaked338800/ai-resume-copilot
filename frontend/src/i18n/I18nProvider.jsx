import { useCallback, useEffect, useMemo, useState } from "react";
import { I18nContext } from "./context.js";
import { createTranslator, initialLanguage, isSupported, storeLanguage } from "./core.js";

// Holds the interface language. Changing it re-renders the same component
// tree (nothing is remounted), so a chosen file, typed job description and
// results already on screen are kept.
export default function I18nProvider({ children }) {
  const [lang, setLang] = useState(initialLanguage);
  const translator = useMemo(() => createTranslator(lang), [lang]);

  const setLanguage = useCallback((code) => {
    if (!isSupported(code)) return;
    setLang(code);
    storeLanguage(code);
  }, []);

  // Document language and direction drive the CSS (logical properties,
  // :lang() rules), screen-reader pronunciation and the browser's own UI.
  useEffect(() => {
    const root = document.documentElement;
    root.lang = translator.lang;
    root.dir = translator.dir;
    document.title = translator.t("meta.title");
    document.querySelector('meta[name="description"]')?.setAttribute("content", translator.t("meta.description"));
  }, [translator]);

  const value = useMemo(() => ({ ...translator, setLanguage }), [translator, setLanguage]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
