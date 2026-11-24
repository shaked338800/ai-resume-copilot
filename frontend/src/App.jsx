import { useState } from "react";
import "./App.css";
import UploadForm from "./components/UploadForm";
import ResultsPanel from "./components/ResultsPanel";
import { analyzeResumeUpload } from "./api";

export default function App() {
  const [status, setStatus] = useState("idle"); // idle | loading | error | success
  const [result, setResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");

  async function handleSubmit(file, jobDescription) {
    setStatus("loading");
    setErrorMessage("");

    try {
      const data = await analyzeResumeUpload(file, jobDescription);
      setResult(data);
      setStatus("success");
    } catch (error) {
      setErrorMessage(error.message);
      setStatus("error");
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <h1>🤖 AI Resume Copilot</h1>
        <p>Analyze your resume against any job description using AI.</p>
      </header>

      <main className="page-main">
        <UploadForm onSubmit={handleSubmit} loading={status === "loading"} />

        {status === "idle" && (
          <div className="empty-state">
            <span className="empty-state-icon" aria-hidden="true">
              📄
            </span>
            <p>Upload a resume and paste a job description above to see your fit analysis here.</p>
          </div>
        )}

        {status === "loading" && (
          <div className="status-banner loading" role="status">
            <span className="spinner" aria-hidden="true" />
            <div className="loading-text">
              <span className="loading-title">Analyzing your resume...</span>
              <span className="loading-subtitle">This can take a little while — please keep this page open.</span>
            </div>
          </div>
        )}

        {status === "error" && (
          <div className="status-banner error" role="alert">
            {errorMessage}
          </div>
        )}

        {status === "success" && result && <ResultsPanel result={result} />}
      </main>
    </div>
  );
}
