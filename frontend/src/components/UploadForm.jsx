import { useRef, useState } from "react";

export default function UploadForm({ onSubmit, loading }) {
  const [file, setFile] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  const [validationError, setValidationError] = useState("");
  const fileInputRef = useRef(null);

  function handleFileChange(event) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    setValidationError("");
  }

  function handleSubmit(event) {
    event.preventDefault();

    if (!file) {
      setValidationError("Please choose a PDF resume to upload.");
      return;
    }
    if (!jobDescription.trim()) {
      setValidationError("Please paste the job description.");
      return;
    }

    setValidationError("");
    onSubmit(file, jobDescription.trim());
  }

  return (
    <form className="upload-form" onSubmit={handleSubmit}>
      <div className="field">
        <label htmlFor="resume-pdf">Resume (PDF)</label>
        <div className="file-input">
          <button
            type="button"
            className="file-input-button"
            onClick={() => fileInputRef.current?.click()}
            disabled={loading}
          >
            Choose file
          </button>
          <span className="file-input-name">
            {file ? file.name : "No file selected"}
          </span>
          <input
            id="resume-pdf"
            ref={fileInputRef}
            type="file"
            accept="application/pdf,.pdf"
            onChange={handleFileChange}
            disabled={loading}
            hidden
          />
        </div>
      </div>

      <div className="field">
        <label htmlFor="job-description">Job description</label>
        <textarea
          id="job-description"
          rows={8}
          placeholder="Paste the job description here..."
          value={jobDescription}
          onChange={(event) => setJobDescription(event.target.value)}
          disabled={loading}
        />
      </div>

      {validationError && <p className="field-error">{validationError}</p>}

      <button type="submit" className="analyze-button" disabled={loading}>
        {loading ? "Analyzing..." : "Analyze"}
      </button>
    </form>
  );
}
