import { useRef, useState } from "react";
import ScoreOverview from "./ScoreOverview";
import { CopyButton, DownloadReportButton } from "./ActionButtons";
import { ChatIcon, CheckIcon, EditIcon, GapIcon, QuoteIcon } from "./Icons";
import { bulletsOf, contentDir, gapItems, questionSourceLabel, questionsOf, stripListMarker } from "../analysis";
import { useI18n } from "../i18n/context";

// Interface text is translated; everything that comes from the analysis
// (strengths, gaps, bullets, quotes, keywords, questions) is shown as it
// arrives, in its own text direction.

function EmptyNote({ children }) {
  return <p className="empty-note">{children}</p>;
}

function FitTab({ strengths, gaps }) {
  const { t } = useI18n();
  return (
    <div className="tab-columns">
      <section aria-labelledby="strengths-title">
        <h3 id="strengths-title" className="section-title">
          <CheckIcon size={18} />
          {t("results.strengths")}
        </h3>
        {strengths.length ? (
          <ul className="item-list">
            {strengths.map((item, i) => (
              <li key={i} className="item is-met" dir="auto">{item}</li>
            ))}
          </ul>
        ) : (
          <EmptyNote>{t("results.noStrengths")}</EmptyNote>
        )}
      </section>
      <section aria-labelledby="gaps-title">
        <h3 id="gaps-title" className="section-title">
          <GapIcon size={18} />
          {t("results.gaps")}
        </h3>
        {gaps.length ? (
          <ul className="item-list">
            {gaps.map(({ label, requirement, detail, tone }, i) => (
              // The row takes the direction of the requirement as written
              // (or of the interface, for a red flag).
              <li key={i} className={`item is-${tone}`} dir={requirement ? contentDir(requirement) : undefined}>
                <span>
                  {label}
                  {label && requirement && " "}
                  {requirement && <bdi>{requirement}</bdi>}
                </span>
                {detail && <span className="item-detail" dir="auto">{detail}</span>}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyNote>{t("results.noGaps")}</EmptyNote>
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
  const { t } = useI18n();
  const lines = bullets.map((b) => stripListMarker(b.bullet));
  const text = lines.map((line) => `• ${line}`).join("\n");
  const html = `<ul>${lines.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>`;
  return (
    <CopyButton
      text={text}
      html={html}
      label={t("actions.copyAll")}
      copiedLabel={t("actions.copiedAll", { count: lines.length })}
      ariaLabel={t("actions.copyAllLabel", { count: lines.length })}
      className="ghost-button"
    />
  );
}

function EditsTab({ suggestions, bullets, keywords }) {
  const { t } = useI18n();
  return (
    <div className="tab-stack">
      <section aria-labelledby="bullets-title">
        <div className="section-head">
          <h3 id="bullets-title" className="section-title">{t("results.bulletsTitle")}</h3>
          {bullets.length > 1 && <CopyAllButton bullets={bullets} />}
        </div>
        <p className="section-lede">{t("results.bulletsLede")}</p>
        {bullets.length ? (
          <ul className="bullet-cards">
            {bullets.map((b, i) => (
              <li key={i} className="bullet-card" dir={contentDir(b.bullet)}>
                <p className="bullet-text" dir="auto">{b.bullet}</p>
                <CopyButton text={stripListMarker(b.bullet)} ariaLabel={t("actions.copyBullet", { text: b.bullet })} />
                {b.evidence && (
                  <p className="bullet-evidence">
                    <QuoteIcon size={14} />
                    <span>
                      {t("results.basedOn")} <bdi>{stripListMarker(b.evidence)}</bdi>
                    </span>
                  </p>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyNote>{t("results.noBullets")}</EmptyNote>
        )}
      </section>

      {suggestions.length > 0 && (
        <section aria-labelledby="suggestions-title">
          <h3 id="suggestions-title" className="section-title">{t("results.suggestions")}</h3>
          <ul className="item-list">
            {suggestions.map((item, i) => (
              <li key={i} className="item is-accent" dir="auto">{item}</li>
            ))}
          </ul>
        </section>
      )}

      {keywords.length > 0 && (
        <section aria-labelledby="keywords-title">
          <h3 id="keywords-title" className="section-title">{t("results.keywordsTitle")}</h3>
          <p className="section-lede">{t("results.keywordsLede")}</p>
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
  const { t } = useI18n();
  if (!questions.length) {
    return <EmptyNote>{t("results.noQuestions")}</EmptyNote>;
  }
  return (
    <section aria-labelledby="questions-title">
      <h3 id="questions-title" className="section-title">{t("results.questionsTitle")}</h3>
      <p className="section-lede">{t("results.questionsLede")}</p>
      <ol className="question-cards">
        {questions.map((q, i) => (
          <li key={i} className="question-card" dir={contentDir(q.question)}>
            <span className="question-number" aria-hidden="true">{i + 1}</span>
            <p className="question-text" dir="auto">{q.question}</p>
            {questionSourceLabel(q.source, t) && (
              <span className="question-source">{questionSourceLabel(q.source, t)}</span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

export default function ResultsPanel({ result }) {
  const i18n = useI18n();
  const { t, dir } = i18n;
  const strengths = result.strengths ?? [];
  const gaps = gapItems(result, i18n);
  const suggestions = result.resume_improvement_suggestions ?? [];
  const keywords = result.recommended_keywords ?? [];
  const bullets = bulletsOf(result);
  const questions = questionsOf(result);

  const tabs = [
    { id: "fit", label: t("results.tabs.fit"), icon: CheckIcon, count: strengths.length + gaps.length },
    { id: "edits", label: t("results.tabs.edits"), icon: EditIcon, count: bullets.length + suggestions.length },
    { id: "interview", label: t("results.tabs.interview"), icon: ChatIcon, count: questions.length },
  ];
  const [active, setActive] = useState("fit");
  const tabRefs = useRef({});

  // Arrow keys follow the visual order, which is reversed right to left.
  function handleTabKey(event, index) {
    const forward = dir === "rtl" ? "ArrowLeft" : "ArrowRight";
    const backward = dir === "rtl" ? "ArrowRight" : "ArrowLeft";
    const delta = event.key === forward ? 1 : event.key === backward ? -1 : 0;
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
        contentLanguage={result.content_language ?? "en"}
        action={<DownloadReportButton result={result} />}
      />

      <div className="details">
        <div className="tabs" role="tablist" aria-label={t("results.tabsLabel")}>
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
