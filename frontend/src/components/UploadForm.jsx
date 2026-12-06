import { useRef, useState } from "react";
import { ArrowRightIcon, CloseIcon, FileIcon, UploadIcon } from "./Icons";

// Mirrors the backend limit on job descriptions (MAX_JOB_DESCRIPTION_LENGTH).
const MAX_JOB_DESCRIPTION = 10000;
const MAX_FILE_BYTES = 5 * 1024 * 1024; // backend rejects PDFs over 5 MB

function formatSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function isPdf(file) {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

export default function UploadForm({ onSubmit, loading }) {
  const [file, setFile] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  const [validationError, setValidationError] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef(null);

  function chooseFile(selected) {
    if (!selected) return;
    if (!isPdf(selected)) {
      setValidationError("Choose a PDF file. Other formats aren't supported yet.");
      return;
    }
    if (selected.size > MAX_FILE_BYTES) {
      setValidationError("This PDF is larger than 5 MB. Upload a smaller file.");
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
      setValidationError("Add your resume as a PDF to continue.");
      return;
    }
    if (!jobDescription.trim()) {
      setValidationError("Paste the job description to continue.");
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
            Your resume
          </span>
          {file ? (
            <div className="file-card">
              <span className="file-card-icon">
                <FileIcon size={22} />
              </span>
              <div className="file-card-text">
                <span className="file-card-name" title={file.name}>
                  {file.name}
                </span>
                <span className="file-card-meta">PDF, {formatSize(file.size)}</span>
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={clearFile}
                disabled={loading}
                aria-label={`Remove ${file.name}`}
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
              <p className="dropzone-title">Drop your PDF here</p>
              <p className="dropzone-hint">or</p>
              <button
                type="button"
                className="secondary-button"
                onClick={() => fileInputRef.current?.click()}
                disabled={loading}
                aria-describedby="resume-label"
              >
                Choose a file
              </button>
              <p className="dropzone-hint">PDF with selectable text, up to 5 MB</p>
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
            Job description
          </label>
          <textarea
            id="job-description"
            placeholder="Paste the full job description, including requirements and nice-to-haves."
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
            disabled={loading}
            aria-describedby="jd-count"
          />
          <span id="jd-count" className={`char-count${overLimit ? " is-over" : ""}`}>
            {charCount.toLocaleString()} / {MAX_JOB_DESCRIPTION.toLocaleString()} characters
          </span>
        </div>
      </div>

      <div className="upload-footer">
        {validationError ? (
          <p className="field-error" role="alert">
            {validationError}
          </p>
        ) : (
          <p className="upload-note">
            Your resume text is sent to AI providers for this analysis. This app doesn't save it.
          </p>
        )}
        <button type="submit" className="primary-button" disabled={loading || overLimit}>
          <span>{loading ? "Analyzing..." : "Analyze match"}</span>
          {!loading && <ArrowRightIcon size={17} />}
        </button>
      </div>
    </form>
  );
}
