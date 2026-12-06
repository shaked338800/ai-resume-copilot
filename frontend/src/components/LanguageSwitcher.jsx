import { useEffect, useId, useRef, useState } from "react";
import { CheckIcon, GlobeIcon } from "./Icons";
import { useI18n } from "../i18n/context";
import { LANGUAGES, languageInfo } from "../i18n/languages";

// Compact language menu for the navbar: a globe button showing the current
// language, opening a short list of languages in their own names.
// Keyboard: Enter / Space / ArrowDown open it on the current language,
// ArrowUp on the last; inside, arrows and Home / End move, Enter / Space
// choose, Escape closes and returns focus to the button, Tab closes.
export default function LanguageSwitcher() {
  const { t, lang, setLanguage } = useI18n();
  const [open, setOpen] = useState(false);
  const rootRef = useRef(null);
  const buttonRef = useRef(null);
  const itemRefs = useRef([]);
  const focusIndex = useRef(0);
  const menuId = useId();
  const current = languageInfo(lang);

  function openMenu(index) {
    focusIndex.current = index;
    setOpen(true);
  }

  function close({ restoreFocus = true } = {}) {
    setOpen(false);
    if (restoreFocus) buttonRef.current?.focus();
  }

  // Focus the chosen item once the menu is rendered.
  useEffect(() => {
    if (open) itemRefs.current[focusIndex.current]?.focus();
  }, [open]);

  // A click or tap anywhere else closes the menu.
  useEffect(() => {
    if (!open) return undefined;
    function handlePointer(event) {
      if (!rootRef.current?.contains(event.target)) close({ restoreFocus: false });
    }
    document.addEventListener("pointerdown", handlePointer);
    return () => document.removeEventListener("pointerdown", handlePointer);
  }, [open]);

  const currentIndex = Math.max(0, LANGUAGES.findIndex((l) => l.code === lang));

  function handleButtonKey(event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      openMenu(currentIndex);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      openMenu(LANGUAGES.length - 1);
    }
  }

  function handleMenuKey(event) {
    const index = itemRefs.current.indexOf(document.activeElement);
    const last = LANGUAGES.length - 1;
    const moves = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: last };
    if (event.key in moves) {
      event.preventDefault();
      const next = (moves[event.key] + LANGUAGES.length) % LANGUAGES.length;
      itemRefs.current[next]?.focus();
    } else if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "Tab") {
      close({ restoreFocus: false });
    }
  }

  function choose(code) {
    setLanguage(code);
    close();
  }

  return (
    <div className="lang" ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        className={`lang-button${open ? " is-open" : ""}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={t("language.button", { language: current.nativeName })}
        onClick={() => (open ? close() : openMenu(currentIndex))}
        onKeyDown={handleButtonKey}
      >
        <GlobeIcon size={16} />
        <span className="lang-code" lang={current.code}>
          {current.short}
        </span>
      </button>

      {open && (
        <ul id={menuId} className="lang-menu" role="menu" aria-label={t("language.menu")} onKeyDown={handleMenuKey}>
          {LANGUAGES.map((language, index) => {
            const selected = language.code === lang;
            return (
              <li key={language.code} role="none">
                <button
                  ref={(el) => (itemRefs.current[index] = el)}
                  type="button"
                  role="menuitemradio"
                  aria-checked={selected}
                  tabIndex={-1}
                  className={`lang-option${selected ? " is-selected" : ""}`}
                  onClick={() => choose(language.code)}
                >
                  <span lang={language.code} dir={language.dir}>
                    {language.nativeName}
                  </span>
                  {selected && <CheckIcon size={15} />}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
