import { useEffect, useRef, useState } from "react";
import { CheckIcon, CopyIcon, DownloadIcon } from "./Icons";
import { useI18n } from "../i18n/context";

// Shows a result state ("Copied", "Copy failed"...) for a moment, then resets.
function useTransientState() {
  const [state, setState] = useState("idle");
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);

  function flash(next, ms) {
    setState(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState("idle"), ms);
  }
  return [state, setState, flash];
}

// Writes plain text, plus an HTML version when given, so pasting into a word
// processor can keep list formatting. Falls back to plain text only.
async function writeClipboard(text, html) {
  if (html && typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
    try {
      await navigator.clipboard.write([
        new ClipboardItem({
          "text/plain": new Blob([text], { type: "text/plain" }),
          "text/html": new Blob([html], { type: "text/html" }),
        }),
      ]);
      return;
    } catch {
      // Some browsers refuse rich clipboard data; plain text still works.
    }
  }
  await navigator.clipboard.writeText(text);
}

// A clipboard write can stay pending indefinitely (e.g. Chrome waits when it
// isn't triggered by a real click), which would leave the button silent.
const CLIPBOARD_TIMEOUT_MS = 3000;

function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("Clipboard write timed out")), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

// Copy button. "Copied" is shown only once the browser confirms the write;
// a rejected or stalled write shows "Copy failed". Only the latest click's
// outcome is shown. The label sits in a polite live region so screen readers
// announce it too.
export function CopyButton({ text, html, label, copiedLabel, failedLabel, ariaLabel, className = "copy-button" }) {
  const { t } = useI18n();
  label ??= t("actions.copy");
  copiedLabel ??= t("actions.copied");
  failedLabel ??= t("actions.copyFailed");
  const [state, , flash] = useTransientState();
  const attempt = useRef(0);

  async function copy() {
    const id = (attempt.current += 1);
    try {
      await withTimeout(writeClipboard(text, html), CLIPBOARD_TIMEOUT_MS);
      if (id === attempt.current) flash("copied", 1600);
    } catch {
      if (id === attempt.current) flash("failed", 3000);
    }
  }

  const current = state === "copied" ? copiedLabel : state === "failed" ? failedLabel : label;
  return (
    <button
      type="button"
      className={`${className}${state === "copied" ? " is-copied" : ""}${state === "failed" ? " is-failed" : ""}`}
      onClick={copy}
      aria-label={state === "idle" ? ariaLabel : current}
    >
      {state === "copied" ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
      <span aria-live="polite">{current}</span>
    </button>
  );
}

const DOWNLOAD_LABEL = {
  idle: "actions.download",
  working: "actions.downloading",
  done: "actions.downloaded",
  failed: "actions.downloadFailed",
};

// Builds the PDF in the browser. The report module (and jsPDF) is fetched only
// on first use, so the results page itself stays light.
// The report's headings and labels follow the interface language; the
// analysis content in it is reproduced as it is.
export function DownloadReportButton({ result }) {
  const i18n = useI18n();
  const [state, setState, flash] = useTransientState();

  async function download() {
    if (state === "working") return;
    setState("working");
    try {
      const { downloadReport } = await import("../reportPdf.js");
      await downloadReport(result, { i18n });
      flash("done", 2400);
    } catch (error) {
      console.error("Could not create the PDF report", error);
      flash("failed", 4000);
    }
  }

  return (
    <button
      type="button"
      className={`ghost-button${state === "done" ? " is-copied" : ""}${state === "failed" ? " is-failed" : ""}`}
      onClick={download}
      aria-busy={state === "working"}
    >
      {state === "done" ? <CheckIcon size={15} /> : <DownloadIcon size={15} />}
      <span aria-live="polite">{i18n.t(DOWNLOAD_LABEL[state])}</span>
    </button>
  );
}
