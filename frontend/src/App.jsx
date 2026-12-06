import { useEffect, useRef, useState } from "react";
import "./App.css";
import UploadForm from "./components/UploadForm";
import ResultsPanel from "./components/ResultsPanel";
import ExampleAnalysis from "./components/ExampleAnalysis";
import LanguageSwitcher from "./components/LanguageSwitcher";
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
import { describeError } from "./errors";
import { useI18n } from "./i18n/context";
import { splitTags } from "./i18n/core";

const REPO_URL = "https://github.com/shaked338800/ai-resume-copilot";

const BENEFITS = [
  { icon: TargetIcon, key: "score" },
  { icon: EditIcon, key: "rewrites" },
  { icon: ChatIcon, key: "interview" },
];

function HeroTitle() {
  const { t } = useI18n();
  return (
    <h1 id="hero-title">
      {splitTags(t("hero.title")).map(({ text, tag }, i) =>
        tag === "accent" ? (
          <span key={i} className="accent-text">
            {text}
          </span>
        ) : (
          text
        ),
      )}
    </h1>
  );
}

export default function App() {
  const { t, lang } = useI18n();
  const [status, setStatus] = useState("idle"); // idle | loading | error | success
  const [result, setResult] = useState(null);
  // The error itself is kept (not its text), so it can be described again in
  // another language if the user switches.
  const [error, setError] = useState(null);
  const outputRef = useRef(null);

  async function handleSubmit(file, jobDescription) {
    setStatus("loading");
    setError(null);

    try {
      // The analysis is written in the interface language chosen now; a
      // later switch keeps it as it is (see ScoreOverview's content note).
      const data = await analyzeResumeUpload(file, jobDescription, lang);
      setResult(data);
      setStatus("success");
    } catch (caught) {
      setError(caught);
      setStatus("error");
    }
  }

  // Bring the outcome (results or error) into view once it arrives.
  useEffect(() => {
    if (status === "success" || status === "error" || status === "loading") {
      outputRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [status]);

  const errorText = status === "error" ? describeError(error, t, lang) : null;

  return (
    <>
      <div className="backdrop" aria-hidden="true" />
      <div className="page">
        <header className="topbar">
          <a className="brand" href="#top" aria-label={t("nav.home")}>
            <LogoMark />
            <span className="brand-name" lang="en">
              AI Resume Copilot
            </span>
          </a>
          <nav className="topnav" aria-label={t("nav.label")}>
            <a href="#how-it-works">{t("nav.howItWorks")}</a>
            <LanguageSwitcher />
            <a href={REPO_URL} target="_blank" rel="noreferrer" className="topnav-github">
              <GitHubIcon size={17} />
              <span>{t("nav.github")}</span>
            </a>
          </nav>
        </header>

        <main id="top">
          <section className="hero" aria-labelledby="hero-title">
            <div className="hero-copy">
              <p className="eyebrow">{t("hero.eyebrow")}</p>
              <HeroTitle />
              <p className="hero-lede">{t("hero.lede")}</p>
              <a className="hero-cta" href="#analyze">
                {t("hero.cta")}
                <ArrowDownIcon size={16} />
              </a>
            </div>
            <div className="hero-visual">
              <ExampleAnalysis />
            </div>
          </section>

          <section id="how-it-works" className="benefits" aria-label={t("benefits.label")}>
            {BENEFITS.map(({ icon: Icon, key }) => (
              <div key={key} className="benefit">
                <span className="benefit-icon">
                  <Icon size={18} />
                </span>
                <div>
                  <h2 className="benefit-title">{t(`benefits.${key}.title`)}</h2>
                  <p className="benefit-text">{t(`benefits.${key}.text`)}</p>
                </div>
              </div>
            ))}
          </section>

          <section id="analyze" className="analyze" aria-label={t("form.sectionLabel")}>
            <UploadForm onSubmit={handleSubmit} loading={status === "loading"} />
          </section>

          <div ref={outputRef} className="output" aria-live="polite">
            {status === "loading" && (
              <div className="loading-card" role="status">
                <span className="spinner" aria-hidden="true" />
                <div>
                  <p className="loading-title">{t("status.loadingTitle")}</p>
                  <p className="loading-subtitle">{t("status.loadingText")}</p>
                </div>
              </div>
            )}

            {status === "error" && (
              <div className="error-card" role="alert">
                <AlertIcon size={20} />
                <div>
                  <p className="error-title">{t("status.errorTitle")}</p>
                  <p className="error-message">{errorText.message}</p>
                  {errorText.detail && (
                    <p className="error-detail">
                      {t("status.serverDetail")}{" "}
                      <bdi lang="en" dir="ltr">
                        {errorText.detail}
                      </bdi>
                    </p>
                  )}
                </div>
              </div>
            )}

            {status === "success" && result && <ResultsPanel result={result} />}
          </div>
        </main>

        <footer className="footer">
          <p>{t("disclaimer")}</p>
        </footer>
      </div>
    </>
  );
}
