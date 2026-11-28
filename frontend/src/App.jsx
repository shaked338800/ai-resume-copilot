import { useEffect, useRef, useState } from "react";
import "./App.css";
import UploadForm from "./components/UploadForm";
import ResultsPanel from "./components/ResultsPanel";
import { LogoMark, AlertIcon } from "./components/Icons";
import { analyzeResumeUpload } from "./api";

export default function App() {
  const [status, setStatus] = useState("idle"); // idle | loading | error | success
  const [result, setResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const outputRef = useRef(null);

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

  // Bring the outcome (results or error) into view once it arrives.
  useEffect(() => {
    if (status === "success" || status === "error" || status === "loading") {
      outputRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [status]);

  return (
    <div className="page">
      <header className="topbar">
        <div className="brand">
          <LogoMark />
          <span className="brand-name">AI Resume Copilot</span>
        </div>
      </header>

      <main>
        <section className="hero" aria-labelledby="hero-title">
          <h1 id="hero-title">See how your resume measures up to the job.</h1>
          <p className="hero-lede">
            Upload your resume and paste a job description. You get a match score built from evidence in
            your resume, the gaps to close, and the questions to prepare for.
          </p>
        </section>

        <UploadForm onSubmit={handleSubmit} loading={status === "loading"} />

        <div ref={outputRef} className="output" aria-live="polite">
          {status === "loading" && (
            <div className="loading-card" role="status">
              <span className="spinner" aria-hidden="true" />
              <div>
                <p className="loading-title">Analyzing your resume</p>
                <p className="loading-subtitle">
                  Checking each job requirement against your resume. This can take a little while, so keep
                  this page open.
                </p>
              </div>
            </div>
          )}

          {status === "error" && (
            <div className="error-card" role="alert">
              <AlertIcon size={20} />
              <div>
                <p className="error-title">The analysis didn't finish</p>
                <p className="error-message">{errorMessage}</p>
              </div>
            </div>
          )}

          {status === "success" && result && <ResultsPanel result={result} />}
        </div>
      </main>

      <footer className="footer">
        <p>
          Scores reflect what your resume shows, not your real-world ability. Review every suggestion before
          using it.
        </p>
      </footer>
    </div>
  );
}
