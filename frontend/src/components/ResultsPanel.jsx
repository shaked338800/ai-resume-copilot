import { useRef, useState } from "react";
import ScoreOverview from "./ScoreOverview";
import { ChatIcon, CheckIcon, CopyIcon, EditIcon, GapIcon, QuoteIcon } from "./Icons";

// Gaps arrive as "Requirement (reason)"; show the reason as secondary text.
function splitGap(text) {
  const match = text.match(/^(.*\S)\s+\((.+)\)$/);
  return match ? { main: match[1], detail: match[2] } : { main: text, detail: "" };
}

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
              <li key={i} className="item is-met">{item}</li>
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
                  <span>{main}</span>
                  {detail && <span className="item-detail">{detail}</span>}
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

// Copies one bullet; the button label confirms for a moment, then resets.
function CopyButton({ text }) {
  const [state, setState] = useState("idle"); // idle | copied | failed
  const timer = useRef(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState("idle"), 1600);
  }

  const label = state === "copied" ? "Copied" : state === "failed" ? "Copy failed" : "Copy";
  return (
    <button
      type="button"
      className={`copy-button${state === "copied" ? " is-copied" : ""}`}
      onClick={copy}
      aria-label={state === "idle" ? `Copy bullet: ${text}` : label}
    >
      {state === "copied" ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
      <span aria-live="polite">{label}</span>
    </button>
  );
}

function EditsTab({ suggestions, bullets, keywords }) {
  return (
    <div className="tab-stack">
      <section aria-labelledby="bullets-title">
        <h3 id="bullets-title" className="section-title">Rewritten resume bullets</h3>
        <p className="section-lede">Each one restates something already in your resume, worded for this job.</p>
        {bullets.length ? (
          <ul className="bullet-cards">
            {bullets.map((b, i) => (
              <li key={i} className="bullet-card">
                <p className="bullet-text">{b.bullet}</p>
                <CopyButton text={b.bullet} />
                {b.evidence && (
                  <p className="bullet-evidence">
                    <QuoteIcon size={14} />
                    <span>Based on: {b.evidence.replace(/^[-•*]\s*/, "")}</span>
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
              <li key={i} className="item is-accent">{item}</li>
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
              <span key={i} className="chip">{k}</span>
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
            <p className="question-text">{q.question}</p>
            {q.source && (
              <span className="question-source">
                {q.source === "retrieved" ? "From our question bank" : "Written for this role"}
              </span>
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
  // Newer API versions add evidence and question provenance; fall back to
  // the plain string lists when they're absent.
  const bullets = result.tailored_bullet_details?.length
    ? result.tailored_bullet_details
    : (result.tailored_bullet_points ?? []).map((bullet) => ({ bullet, evidence: "" }));
  const questions = result.interview_question_details?.length
    ? result.interview_question_details
    : (result.interview_questions ?? []).map((question) => ({ question, source: null }));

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
