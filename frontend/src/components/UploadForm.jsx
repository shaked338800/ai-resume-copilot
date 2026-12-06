import { useRef, useState } from "react";
import { ArrowRightIcon, CloseIcon, FileIcon, UploadIcon } from "./Icons";
import { useI18n } from "../i18n/context";

// Mirrors the backend limit on job descriptions (MAX_JOB_DESCRIPTION_LENGTH).
const MAX_JOB_DESCRIPTION = 10000;
const MAX_FILE_BYTES = 5 * 1024 * 1024; // backend rejects PDFs over 5 MB

function formatSize(bytes, t, formatNumber) {
  if (bytes < 1024 * 1024) return t("form.sizeKb", { size: Math.max(1, Math.round(bytes / 1024)) });
  const megabytes = formatNumber(bytes / (1024 * 1024), { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return t("form.sizeMb", { size: megabytes });
}

function isPdf(file) {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

export default function UploadForm({ onSubmit, loading }) {
  const { t, formatNumber } = useI18n();
  const [file, setFile] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  // A catalog key rather than text, so the message follows a language switch.
  const [validationError, setValidationError] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef(null);

  function chooseFile(selected) {
    if (!selected) return;
    if (!isPdf(selected)) {
      setValidationError("form.errors.notPdf");
      return;
    }
    if (selected.size > MAX_FILE_BYTES) {
      setValidationError("form.errors.tooLarge");
      return;
    }
    setFile(selected);
    setValidationError("");
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (!loading) chooseFile(event.dataTransfer.files?.[0]);
  }

  function clearFile() {
    setFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (!file) {
      setValidationError("form.errors.missingFile");
      return;
    }
    if (!jobDescription.trim()) {
      setValidationError("form.errors.missingJob");
      return;
    }
    setValidationError("");
    onSubmit(file, jobDescription.trim());
  }

  const charCount = jobDescription.length;
  const overLimit = charCount > MAX_JOB_DESCRIPTION;

  return (
    <form className="upload-panel" onSubmit={handleSubmit} noValidate>
      <div className="upload-grid">
        <div className="field">
          <span className="field-label" id="resume-label">
            <span className="step" aria-hidden="true">1</span>
            {t("form.resumeLabel")}
          </span>
          {file ? (
            <div className="file-card">
              <span className="file-card-icon">
                <FileIcon size={22} />
              </span>
              <div className="file-card-text">
                <span className="file-card-name" title={file.name} dir="auto">
                  {file.name}
                </span>
                <span className="file-card-meta">{t("form.fileMeta", { size: formatSize(file.size, t, formatNumber) })}</span>
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={clearFile}
                disabled={loading}
                aria-label={t("form.removeFile", { name: file.name })}
              >
                <CloseIcon size={18} />
              </button>
            </div>
          ) : (
            <div
              className={`dropzone${dragging ? " is-dragging" : ""}`}
              onDragOver={(event) => {
                event.preventDefault();
                if (!loading) setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
            >
              <span className="dropzone-icon">
                <UploadIcon size={22} />
              </span>
              <p className="dropzone-title">{t("form.dropTitle")}</p>
              <p className="dropzone-hint">{t("form.or")}</p>
              <button
                type="button"
                className="secondary-button"
                onClick={() => fileInputRef.current?.click()}
                disabled={loading}
                aria-describedby="resume-label"
              >
                {t("form.chooseFile")}
              </button>
              <p className="dropzone-hint">{t("form.dropHint")}</p>
            </div>
          )}
          <input
            id="resume-pdf"
            ref={fileInputRef}
            type="file"
            accept="application/pdf,.pdf"
            onChange={(event) => chooseFile(event.target.files?.[0])}
            disabled={loading}
            hidden
          />
        </div>

        <div className="field">
          <label className="field-label" htmlFor="job-description">
            <span className="step" aria-hidden="true">2</span>
            {t("form.jobLabel")}
          </label>
          <textarea
            id="job-description"
            placeholder={t("form.jobPlaceholder")}
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
            disabled={loading}
            aria-describedby="jd-count"
          />
          <span id="jd-count" className={`char-count${overLimit ? " is-over" : ""}`}>
            {t("form.charCount", { count: charCount, max: MAX_JOB_DESCRIPTION })}
          </span>
        </div>
      </div>

      <div className="upload-footer">
        <div className="upload-notes">
          {validationError ? (
            <p className="field-error" role="alert">
              {t(validationError)}
            </p>
          ) : (
            <p className="upload-note">{t("form.privacyNote")}</p>
          )}
          <p className="upload-note upload-note-language">{t("form.languageNote")}</p>
        </div>
        <button type="submit" className="primary-button" disabled={loading || overLimit}>
          <span>{loading ? t("form.submitting") : t("form.submit")}</span>
          {!loading && <ArrowRightIcon size={17} />}
        </button>
      </div>
    </form>
  );
}
