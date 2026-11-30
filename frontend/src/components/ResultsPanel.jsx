import { useRef, useState } from "react";
import ScoreOverview from "./ScoreOverview";
import { CopyButton, DownloadReportButton } from "./ActionButtons";
import { ChatIcon, CheckIcon, EditIcon, GapIcon, QuoteIcon } from "./Icons";
import { bulletsOf, questionSourceLabel, questionsOf, splitGap, stripListMarker } from "../analysis";

function EmptyNote({ children }) {
  return <p className="empty-note">{children}</p>;
}

function FitTab({ strengths, gaps }) {
  return (
    <div className="tab-columns">
      <section aria-labelledby="strengths-title">
        <h3 id="strengths-title" className="section-title">
          <CheckIcon size={18} />
          Strengths
        </h3>
        {strengths.length ? (
          <ul className="item-list">
            {strengths.map((item, i) => (
              <li key={i} className="item is-met" dir="auto">{item}</li>
            ))}
          </ul>
        ) : (
          <EmptyNote>No strengths could be confirmed from your resume for this role.</EmptyNote>
        )}
      </section>
      <section aria-labelledby="gaps-title">
        <h3 id="gaps-title" className="section-title">
          <GapIcon size={18} />
          Gaps to close
        </h3>
        {gaps.length ? (
          <ul className="item-list">
            {gaps.map((gap, i) => {
              const { main, detail } = splitGap(gap);
              return (
                <li key={i} className={`item ${gap.startsWith("Red flag") ? "is-missing" : "is-partial"}`}>
                  <span dir="auto">{main}</span>
                  {detail && <span className="item-detail" dir="auto">{detail}</span>}
                </li>
              );
            })}
          </ul>
        ) : (
          <EmptyNote>Your resume covers every requirement we found.</EmptyNote>
        )}
      </section>
    </div>
  );
}

function escapeHtml(text) {
  return text.replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}

// All bullets at once: one "• " line each as plain text, plus a real list as
// HTML so Word or Google Docs paste them as bullet points.
function CopyAllButton({ bullets }) {
  const lines = bullets.map((b) => stripListMarker(b.bullet));
  const text = lines.map((line) => `• ${line}`).join("\n");
  const html = `<ul>${lines.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>`;
  return (
    <CopyButton
      text={text}
      html={html}
      label="Copy all"
      copiedLabel={`Copied ${lines.length} bullets`}
      ariaLabel={`Copy all ${lines.length} rewritten bullets`}
      className="ghost-button"
    />
  );
}

function EditsTab({ suggestions, bullets, keywords }) {
  return (
    <div className="tab-stack">
      <section aria-labelledby="bullets-title">
        <div className="section-head">
          <h3 id="bullets-title" className="section-title">Rewritten resume bullets</h3>
          {bullets.length > 1 && <CopyAllButton bullets={bullets} />}
        </div>
        <p className="section-lede">Each one restates something already in your resume, worded for this job.</p>
        {bullets.length ? (
          <ul className="bullet-cards">
            {bullets.map((b, i) => (
              <li key={i} className="bullet-card">
                <p className="bullet-text" dir="auto">{b.bullet}</p>
                <CopyButton text={stripListMarker(b.bullet)} ariaLabel={`Copy bullet: ${b.bullet}`} />
                {b.evidence && (
                  <p className="bullet-evidence">
                    <QuoteIcon size={14} />
                    <span>Based on: <bdi>{stripListMarker(b.evidence)}</bdi></span>
                  </p>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyNote>No bullets could be rewritten using only facts from your resume.</EmptyNote>
        )}
      </section>

      {suggestions.length > 0 && (
        <section aria-labelledby="suggestions-title">
          <h3 id="suggestions-title" className="section-title">Suggestions</h3>
          <ul className="item-list">
            {suggestions.map((item, i) => (
              <li key={i} className="item is-accent" dir="auto">{item}</li>
            ))}
          </ul>
        </section>
      )}

      {keywords.length > 0 && (
        <section aria-labelledby="keywords-title">
          <h3 id="keywords-title" className="section-title">Keywords from the job description</h3>
          <p className="section-lede">Add these only where they truthfully describe your experience.</p>
          <div className="chips">
            {keywords.map((k, i) => (
              <span key={i} className="chip" dir="auto">{k}</span>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function InterviewTab({ questions }) {
  if (!questions.length) {
    return <EmptyNote>No interview questions were generated for this analysis.</EmptyNote>;
  }
  return (
    <section aria-labelledby="questions-title">
      <h3 id="questions-title" className="section-title">Questions to prepare for</h3>
      <p className="section-lede">Based on the job's requirements and the gaps in your resume.</p>
      <ol className="question-cards">
        {questions.map((q, i) => (
          <li key={i} className="question-card">
            <span className="question-number" aria-hidden="true">{i + 1}</span>
            <p className="question-text" dir="auto">{q.question}</p>
            {questionSourceLabel(q.source) && (
              <span className="question-source">{questionSourceLabel(q.source)}</span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

export default function ResultsPanel({ result }) {
  const strengths = result.strengths ?? [];
  const gaps = result.gaps ?? [];
  const suggestions = result.resume_improvement_suggestions ?? [];
  const keywords = result.recommended_keywords ?? [];
  const bullets = bulletsOf(result);
  const questions = questionsOf(result);

  const tabs = [
    { id: "fit", label: "Strengths and gaps", icon: CheckIcon, count: strengths.length + gaps.length },
    { id: "edits", label: "Resume edits", icon: EditIcon, count: bullets.length + suggestions.length },
    { id: "interview", label: "Interview prep", icon: ChatIcon, count: questions.length },
  ];
  const [active, setActive] = useState("fit");
  const tabRefs = useRef({});

  function handleTabKey(event, index) {
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = tabs[(index + delta + tabs.length) % tabs.length];
    setActive(next.id);
    tabRefs.current[next.id]?.focus();
  }

  return (
    <div className="results">
      <ScoreOverview
        score={result.match_score}
        summary={result.summary}
        breakdown={result.score_breakdown}
        injectionSuspected={result.prompt_injection_suspected}
        action={<DownloadReportButton result={result} />}
      />

      <div className="details">
        <div className="tabs" role="tablist" aria-label="Analysis details">
          {tabs.map((tab, index) => {
            const Icon = tab.icon;
            const selected = active === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => (tabRefs.current[tab.id] = el)}
                id={`tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls={`panel-${tab.id}`}
                tabIndex={selected ? 0 : -1}
                className={`tab${selected ? " is-active" : ""}`}
                onClick={() => setActive(tab.id)}
                onKeyDown={(event) => handleTabKey(event, index)}
              >
                <Icon size={17} />
                <span>{tab.label}</span>
                <span className="tab-count">{tab.count}</span>
              </button>
            );
          })}
        </div>

        <div
          id={`panel-${active}`}
          role="tabpanel"
          aria-labelledby={`tab-${active}`}
          className="tab-panel"
          tabIndex={0}
        >
          {active === "fit" && <FitTab strengths={strengths} gaps={gaps} />}
          {active === "edits" && <EditsTab suggestions={suggestions} bullets={bullets} keywords={keywords} />}
          {active === "interview" && <InterviewTab questions={questions} />}
        </div>
      </div>
    </div>
  );
}
