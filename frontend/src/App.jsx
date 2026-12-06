import { useEffect, useRef, useState } from "react";
import "./App.css";
import UploadForm from "./components/UploadForm";
import ResultsPanel from "./components/ResultsPanel";
import ExampleAnalysis from "./components/ExampleAnalysis";
import {
  LogoMark,
  AlertIcon,
  ArrowDownIcon,
  ChatIcon,
  EditIcon,
  GitHubIcon,
  TargetIcon,
} from "./components/Icons";
import { analyzeResumeUpload } from "./api";
import { DISCLAIMER } from "./analysis";

const REPO_URL = "https://github.com/shaked338800/ai-resume-copilot";

const BENEFITS = [
  {
    icon: TargetIcon,
    title: "Evidence-based score",
    text: "Each requirement is checked against your resume. The score is calculated from that evidence, not guessed by the AI.",
  },
  {
    icon: EditIcon,
    title: "Grounded rewrites",
    text: "Bullets are reworded from lines already in your resume. Claims that can't be verified are removed.",
  },
  {
    icon: ChatIcon,
    title: "Interview prep for the role",
    text: "Questions matched to the role, its seniority and your gaps, partly from a curated question bank.",
  },
];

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
    <>
      <div className="backdrop" aria-hidden="true" />
      <div className="page">
        <header className="topbar">
          <a className="brand" href="#top" aria-label="AI Resume Copilot, back to top">
            <LogoMark />
            <span className="brand-name">AI Resume Copilot</span>
          </a>
          <nav className="topnav" aria-label="Main">
            <a href="#how-it-works">How it works</a>
            <a href={REPO_URL} target="_blank" rel="noreferrer" className="topnav-github">
              <GitHubIcon size={17} />
              <span>GitHub</span>
            </a>
          </nav>
        </header>

        <main id="top">
          <section className="hero" aria-labelledby="hero-title">
            <div className="hero-copy">
              <p className="eyebrow">Resume vs. job description</p>
              <h1 id="hero-title">
                See how your resume <span className="accent-text">measures up</span> to the job.
              </h1>
              <p className="hero-lede">
                Upload your resume and paste a job description. You get a match score built from evidence in your
                resume, the gaps to close, and the questions to prepare for.
              </p>
              <a className="hero-cta" href="#analyze">
                Start an analysis
                <ArrowDownIcon size={16} />
              </a>
            </div>
            <div className="hero-visual">
              <ExampleAnalysis />
            </div>
          </section>

          <section id="how-it-works" className="benefits" aria-label="How it works">
            {BENEFITS.map(({ icon: Icon, title, text }) => (
              <div key={title} className="benefit">
                <span className="benefit-icon">
                  <Icon size={18} />
                </span>
                <div>
                  <h2 className="benefit-title">{title}</h2>
                  <p className="benefit-text">{text}</p>
                </div>
              </div>
            ))}
          </section>

          <section id="analyze" className="analyze" aria-label="Analyze your resume">
            <UploadForm onSubmit={handleSubmit} loading={status === "loading"} />
          </section>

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
          <p>{DISCLAIMER}</p>
        </footer>
      </div>
    </>
  );
}
