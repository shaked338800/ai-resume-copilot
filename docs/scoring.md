# Scoring: score-v1 (evidence-based hybrid scoring)

The match score is computed **in Python** from requirement-level evidence.
The LLM never sets it: any `match_score` the model returns is ignored. The
model's only influence is its assessment of *concept* requirements (lines
with no known skill term), and even then it must cite resume quotes that the
server verifies.

Code: `app/services/requirements.py` (job description), `resume_profile.py`
(resume), `skills.py` (vocabulary), `scoring.py` (formula), wired together
in `ai_service.py`. Every API response includes a `score_breakdown`
showing how its score was produced.

## Pipeline

1. **Prompt-injection screening** (`injection.py`) on both inputs. In the resume,
   suspicious sentences are removed. In the job description, the whole line is
   removed, so an injection's follow-up sentence can't become a requirement.
   Removed text is flagged (`prompt_injection_locations`).
2. **Requirement parsing** (Python, deterministic).
3. **Resume structure** (Python): sections, dated roles, years of experience.
4. **LLM call**: narrative fields plus assessments for concept requirements only.
5. **Verification and scoring** (Python).
6. **Gaps** are generated from the scored requirements. Strengths and bullets
   are filtered against the evidence.

## 1. Job requirements

- **Sections.** Lines under `Requirements` / `Qualifications` / `Must have` /
  `What you bring` (and similar) are *required*. Lines under `Nice to have` /
  `Preferred` / `Bonus` are *optional*. Lines under `Responsibilities`,
  `About you`, `About us` and `Benefits` are **not** requirements.
- **Inline markers.** "nice to have", "preferred", "is a plus", "ideally",
  "would help" make *that clause* optional ("PostgreSQL every day, and some
  Kubernetes would help" → PostgreSQL required, Kubernetes optional).
- **AND / OR.** A line is split into AND-components on `,` `;` `and` `&`
  `as well as`; known skills joined by `or` / `/` (optionally "or another …")
  are OR-alternatives:
  `FastAPI or Django` → one component, either satisfies it;
  `PostgreSQL, Docker and AWS` → three components, each counts 1/3 of the line.
  Parenthesised lists are treated as examples ("AWS (EKS, IAM, VPC)" → AWS)
  unless they hold the only skill names.
- **Categories** (by keyword): `credential` (license, certification,
  certified, known credentials such as RN, BLS, ACLS), `experience_years`
  (an explicit "N+ years"), `seniority` (senior, lead, mentor, principal…),
  `soft_skill` (communication, stakeholders, collaboration…), otherwise `skill`.
- **Years lines.** "3+ years of backend development in Python" becomes a years
  component (minimum 3, scope {backend, python}) **plus** a Python skill
  component. "8+ years of X, 3+ in a lead role" is split into a years
  requirement and a separate seniority requirement.
- **Generic language** ("team player", "fast-paced", "self-starter",
  "passionate"…) is dropped unless the line also names a skill.
- **Deduplication.** Each skill is scored once. Required comes before
  optional, first occurrence wins, and a requirement left with nothing new is
  dropped. This avoids double penalties ("PostgreSQL" required twice, or
  required and optional).
- **Missing sections.** If no section headings are recognised, every sentence
  naming a known skill becomes a required requirement (`source: inferred`).
  If none name one either, each substantive sentence becomes a concept
  requirement for the model. Inferred requirements are **never mandatory**.
- At most 20 requirements are kept.

**Mandatory** = in an explicit required section **and** either a credential or
an explicit minimum number of years. Only mandatory requirements can cap the
score.

## 2. Resume structure and experience

- **Sections**: header (before the first heading), experience, projects,
  skills (also "keywords", "technologies", "tools"), education,
  certifications/licenses, summary, other (unrecognised ALL-CAPS headings).
- **Roles** are dated lines in the experience section; the lines that follow
  belong to that role. Only experience-section roles count as professional
  experience. Projects and education are not counted as professional
  **years**, but they do count as demonstrated **skills** (below).
- **Dates**: `Mon YYYY`, `MM/YYYY`, `YYYY-MM`, `YYYY`, followed by an end date or
  `present` / `current` / `now`.
- **Reference date**: "present" means an explicit reference date. The API
  uses the current date; evaluations pass a fixed date (default 2026-11-25),
  so results are reproducible.
- **Ambiguity is resolved conservatively**: a start year without a month means
  December of that year; an end year without a month means January; an end
  month counts up to its first day. Ambiguity can therefore only shorten the
  counted period. Roles without parseable dates are not counted, and both
  cases are reported in `experience_notes`.
- **Overlaps**: periods are merged before summing, so concurrent jobs are not
  double counted.
- **Overall vs specific years**: overall = all dated roles. A scoped years
  requirement counts only roles whose text mentions the scope. Domains
  (backend, frontend, data engineering, ICU…) and technologies are separate
  groups, and **each** group present in the requirement must match ("years of
  backend development in Python" doesn't count a frontend job that ran a few
  Python scripts).
- **Domain evidence**: a role also matches the **backend** domain without
  naming it when it mentions at least two distinct backend-typical skills, at
  least one of them an API/server framework (REST API, GraphQL, gRPC, FastAPI,
  Django, Flask, Express, Node.js); databases, caches and queues count as the
  second. A "Software Engineer" role building FastAPI services on PostgreSQL is
  backend work; a data analyst querying PostgreSQL and MySQL, a single
  framework mention, or plain Python scripting is not. Years are never
  credited to a domain just because they are employment years. Other domains
  still need the role to name them.

## 3. Skill vocabulary (`skills.py`)

| Relationship | Example | Credit |
|---|---|---|
| exact / genuine alias | K8s = Kubernetes, Postgres = PostgreSQL, JS = JavaScript, WCAG → accessibility | full |
| member (a specific tool satisfies a category) | GitHub Actions → CI/CD, Django → Python, A/B testing → statistics, Kafka → "message queue" | full (one direction only) |
| related technology | Flask ↔ Django, MySQL ↔ PostgreSQL, GCP ↔ AWS, Angular/Vue ↔ React | × 0.5, reported as *transferable* |

Categories added in Phase 4: **automated testing** (satisfied by pytest,
unittest, Jest, Vitest, Mocha or end-to-end testing), **end-to-end testing**
(Cypress, Playwright, Selenium; unit-test frameworks don't count), and HTTP
API frameworks **FastAPI and Express as members of REST API** (Django and
Flask also render pages, so they don't count alone). Within one phrase, a
category next to its own member only describes it: "Automated testing with
pytest" and "Cypress end-to-end testing" each have one component (pytest,
Cypress), while separately listed skills ("Python and Django") stay separate.

Distinct tools are kept distinct even when they solve similar problems: AWS ECS is **not** related to
Kubernetes, so ECS experience neither satisfies nor partially satisfies a Kubernetes requirement.

Ordinary-English short names are case-sensitive (`Go`, `TS`, `ML`, `RN`,
`UI`, `Node`, `Express`), so "go home", "the rest of the team" or "express
interest" don't match. The
vocabulary is small and curated (~100 entries). Unknown technologies aren't
ignored: a line with no known term is assessed by the model as a concept
requirement.

## 4. Evidence levels

For each skill component, Python finds the best line in the resume:

| Level | Credit | Rule |
|---|---|---|
| demonstrated | 1.0 | mentioned in an experience or project line, or an education line describing work (thesis, coursework project) |
| credentialed | 1.0 | a credential requirement, mentioned anywhere (certifications, header such as "Name, RN", skills…) |
| listed | 0.3 | only in a skills/keywords list, summary, header or unrecognised section |
| negated | 0 | the line says the candidate lacks it ("never used X", "no (professional) experience with X", "not familiar with X") |
| none | 0 | not found |

Related technologies earn `0.5 ×` the credit of their evidence (demonstrated
→ 0.5, listed → 0.15), reported as `partial`. They are listed separately
from direct evidence in the breakdown (`transferable`), never as evidence for
the skill itself.

**Precedence for each component:**

1. Direct evidence (exact, alias or member) anywhere in the resume: its credit
   (or the related credit, if that's higher, e.g. the exact skill is only listed
   but a related one is demonstrated).
2. Otherwise, if the resume **explicitly negates the required skill**
   ("No professional experience with React"): **0**. Related technologies are
   still shown as transferable but earn nothing. Negating a related technology
   ("never used Vue") does not negate the required one.
3. Otherwise, related technology: × 0.5.
4. Otherwise: none.

A negation cue only counts when followed by an experience word, so "with no
downtime using Kubernetes" is not negation. A negated line never counts as
positive evidence; in the breakdown it appears with relation `negated` to
explain the zero.

**Resume evidence is a claim, not proof.** "Demonstrated" means *the resume
describes using it*. The score measures how well the resume supports each
requirement; it doesn't verify real-world experience.

### Concept requirements (model-assessed)

For lines with no known skill (e.g. "Ventilator management and hemodynamic
monitoring", "Clear communication with stakeholders", "Experience mentoring
engineers"), the model returns `met | partial | not_met` and verbatim quotes.
A verified quote is **necessary but not sufficient**:

- Quotes that don't appear in the resume are discarded. With no verified
  quote, credit is 0, whatever the model said.
- The quote's resume section sets the level (demonstrated / listed /
  credentialed) exactly as above. A quote from a negated line counts as 0.
- `partial` status: × 0.5.
- If the quote shares no topical word with the requirement (5-letter word stems,
  ignoring a short stop-list), the evidence is treated as inferred: × 0.5.
  Example: "Presented findings to leadership" for "communication".
- `not_met` or no assessment: 0.

## 5. Formula

```
s_i   = mean credit of requirement i's components
        (skill components, years component = min(1, years_found / years_required),
         or the single concept assessment)

Listed-only cap: total self-declared listed credit (skills/keywords lists,
summary, header) may not exceed the rest of the credit (demonstrated,
credentialed, partial, education). If it does, every capped listed
contribution is scaled by  other_total / listed_total
(reported as listed_credit_scale).

R     = Σ wᵢ·sᵢ / Σ wᵢ over required items      (if none: R = O, or 0)
O     = Σ wᵢ·sᵢ / Σ wᵢ over optional items      (if none: O = R)
base  = 100 × (0.85·R + 0.15·O)
caps  = 45 if a mandatory credential has a missing component
        60 if mandatory years_found < 50% of years_required
score = round(clamp(min(base, caps), 0, 100))
```

| Constant | Value | Why |
|---|---|---|
| Category weight: skill, experience_years, seniority, credential | 1.0 | equally important by default |
| Category weight: soft_skill | 0.5 | hard to evidence from a resume |
| Required / optional share | 0.85 / 0.15 | a candidate with every required skill and no nice-to-haves scores 85; one with only nice-to-haves scores at most 15 + whatever required credit they have |
| Listed credit | 0.3 | a skills list is weak evidence |
| Related factor | 0.5 | transferable but not the same skill |
| Partial / inferred factor | 0.5 | model-judged partial or topic-inferred evidence |
| Credential cap | 45 | a missing mandatory license usually disqualifies; still shows partial fit |
| Years cap | 60 below 50% of mandatory years | a large shortfall limits fit; smaller shortfalls only reduce credit linearly |

**Keyword stuffing and listed credit (0.3 vs the "≤ 20" target).** With a flat
0.3 per listed skill, a resume that lists every required skill but
demonstrates none would score 100 × 0.85 × 0.3 ≈ 26. The listed-only cap
resolves this structurally rather than by lowering 0.3: a skills list can
corroborate experience but not replace it. With no demonstrated evidence the
listed credit scales to 0. A real engineer whose experience covers most
requirements still gets full listed credit for the rest.

**Fairness review of the cap (early-career candidates).** The cap targets one
pattern: skills declared in a list with no work behind them at all. It is
checked against early-career profiles (tests in `tests/test_scoring.py`):

| Profile | Effect |
|---|---|
| Recent graduate with academic or personal projects | Projects (and described thesis/coursework work) are *demonstrated*, so they corroborate the skills list; no scaling. |
| Graduate with coursework only ("Relevant coursework: Python, SQL") | Education mentions earn listed credit (0.3) and are **not** capped, so the score is low but not zero. |
| Junior with one job and a short skills list | Not capped while listed credit ≤ demonstrated credit (e.g. 1 demonstrated + 3 listed). |
| Junior with one demonstrated skill and a long list | Listed credit is scaled down proportionally, never to zero while some work is demonstrated. |
| Keyword list with no demonstrated work | Listed credit scaled to 0. |

These values are the initial hypothesis from the Phase 2C proposal. They were
not tuned to individual evaluation cases, and the held-out challenge set
(`evals/dataset/challenge_cases.json`) was written before the implementation.

## 6. Strengths, gaps, bullets

- **Gaps** are generated from **every** requirement with credit < 1,
  required and nice-to-have, with the reason: not shown / listed but not shown
  in work / "not shown; related experience: X" / the resume states no
  experience (plus any transferable skills) / N years found for M required /
  the model's note for concept items. Related experience therefore never hides
  a missing skill. A fully met requirement can't appear as a gap. A partly met
  requirement with several components names them, e.g. "Automated testing and
  CI/CD (shown: Automated testing (pytest); missing: CI/CD)"; the same text is
  the requirement's `note` in `score_breakdown`.
- **Structured gaps and notes.** The `gaps` strings and requirement `note`s
  are English. The same information is also returned as data, built in the
  same function so the two can't drift apart: `gap_details` (one entry per
  gap, in the same order: a `kind` such as `years_short`, `components`,
  `related`, `negated`, `listed`, `model_note`, `not_shown` or `injection`,
  plus the requirement text and the values that kind needs) and, per
  requirement, `note_code`, `model_note` and `note_components`. The frontend
  words gaps and notes in the interface language from this data; in English
  its wording equals the API's strings (checked by `npm run i18n:check`).
  Requirement text, skill names and the model's notes are passed through
  exactly as written.
- **Strengths** from the model are kept only if every skill they name is
  demonstrated (or a credential is present), and only if any years they claim
  fit the computed experience: no more than the whole dated career, and no
  more than the scoped years of a years requirement whose scope they name
  (0.5-year rounding tolerance). Years are recognized in every output
  language ("5 years", "5 años", "5 o más años", "5 שנות", "שנתיים" = 2). The model is also given those scoped years
  (`scoped_experience_years` in `candidate_facts`). If no strengths survive,
  they're generated from fully met requirements.
- **Tailored bullets** must quote evidence from an experience, project or
  described-education line. A skills-list quote can't support a bullet. This
  is on top of the Phase 2A grounding checks, which are now alias-aware
  (a bullet saying "Kubernetes" for a resume saying "K8s" is supported).

## 7. Edge cases

| Case | Behavior |
|---|---|
| No optional section | O = R |
| No required section but optional items | R = O |
| No recognisable requirements at all | concept requirements from sentences; if the description is empty, score 0 |
| Prose job description | inferred requirements, no caps |
| Unparseable dates | role not counted, noted |
| Overlapping jobs | merged |
| Projects only, no jobs | skills demonstrated, professional years 0 |
| Related tech only | 0.5 per component |
| Exact skill only listed but related tech demonstrated | the higher of 0.3 and 0.5 |
| Negated and demonstrated elsewhere | demonstrated wins (a positive mention exists) |
| Negated, related tech demonstrated | 0; related tech shown as transferable |
| Model omits an assessment / invents a quote | 0 for that requirement |
| Model returns its own `match_score` / `gaps` | ignored |

## Known limitations

- The vocabulary is curated and small. Unknown technologies fall back to model
  assessment, and genuine synonyms missing from it are treated as "not found".
- Requirement parsing is heuristic. Unusual job-description layouts may be
  mis-sectioned, and only explicit "N+ years" phrases are recognised.
- "Demonstrated" means *mentioned in an experience or project line*. It doesn't
  measure depth, recency or seniority of use.
- Concept requirements still depend on the model's judgement (bounded by quote
  verification and the topical-overlap check).
- Injection screening is pattern-based. Paraphrased injections can get through;
  text they add to the skills section earns at most listed credit.

## Resolved issues

### Scoped years contradicted the strengths (found in Phase 3B, fixed in Phase 4)

For the synthetic resume in `tests/synthetic_data.py`, the strengths said
"4 years of Python backend development with FastAPI" while the gaps said
"about 0.0 years found for 4+ required" and a years cap applied, although
`overall_professional_years` was 5.07. Cause: the `backend` domain was
satisfied only by the literal word "backend", which neither role contained.
Fix: domain evidence from backend-typical skills (section 2), scoped years
passed to the model, and strengths whose years claims contradict the computed
figures are dropped (section 6). Regression tests: `tests/test_scoring.py`
("Phase 4" section). Resume headlines and summaries still don't count as
evidence for a role.
