# Evaluation framework

A small, reproducible harness for measuring the analysis pipeline's behavior
on synthetic resume/job pairs, so changes (prompts, scoring, models) can be
compared with numbers rather than impressions.

It calls the real pipeline (`app.services.ai_service.analyze_resume`) exactly
as the API does. The only thing it adds is instrumentation: LiteLLM calls are
wrapped to count tokens and calls, and grounding removal reasons are recorded.
It does not change prompts, scoring or analysis behavior.

## Quick start

From the repository root, with the backend's `.env` configured:

```bash
source .venv/bin/activate

python -m evals list                                   # offline: show the dataset
python -m evals run --cases backend_strong,backend_weak --repetitions 2 --label smoke
python -m evals run --category prompt_injection_resume
python -m evals run                                    # all 18 cases, 1 repetition
python -m evals report evals/results/<run>.json        # offline: re-render a summary
python -m evals compare evals/results/<a>.json evals/results/<b>.json --out comparison.md
```

Each `run` writes two files to `evals/results/`:

- `<timestamp>_<commit>[_label].json`: everything, including metadata (model,
  embedding model, git commit and dirty flag, app config, eval settings, dataset
  version and hash, timestamp), every attempt, and the summary.
- `<timestamp>_<commit>[_label].md`: a readable summary.

Results are git-ignored by default. To keep a run as a reference, copy it into
[`evals/baselines/`](baselines/README.md) under a descriptive name and document it there.
The only committed run so far is a **smoke** run (5 cases × 2 repetitions), not a complete baseline.

## Output languages

`run --output-language he` (or `es`) runs the same cases with the analysis
text written in that language, exactly as the API's `output_language` does
(default `en`). Each attempt then also records `checks.language`: how much of
the model-written prose is in the requested language (`app.languages.detect_language`, the rough function-word /
script heuristic), whether rewritten bullets are in the resume's language,
and whether keywords are copied verbatim from the job description. Compare a
run against an English run of the same cases for score, requirement-state,
token and latency differences. Checks that match English words
(`question_relevance`, injection obedience markers) aren't comparable across
languages. Results so far, and what they don't show, are in
[`baselines/phase2b-multilingual_2026-12-06.md`](baselines/phase2b-multilingual_2026-12-06.md).

## Cost and rate limits

`run` uses real API quota. On Groq's free tier, one analysis is roughly
5,500-6,000 tokens against a limit of 8,000 tokens per minute, so the runner
**paces itself to about one analysis per minute** (`--tpm-budget`, default
7500; `--estimated-tokens`, default 6500). The full dataset at one repetition
is therefore about 18 minutes and ~105k tokens, so check your daily quota
before running everything with several repetitions.

- A per-minute rate limit is recorded as `rate_limited`, then retried after the
  provider's suggested wait (`--max-rate-limit-retries`, default 1).
- A daily-quota rate limit or a provider configuration error (bad key,
  unknown model) **stops the run**. The results so far are still saved.
- Rate-limited attempts are kept separate from failures and don't count
  against schema success.

## Dataset

`dataset/cases.json`: 18 synthetic cases over 7 job descriptions. All names,
employers and numbers are fictional, and there's no contact information (a
unit test enforces the latter).

| Category | Cases |
|---|---|
| Strong match | `backend_strong`, `nurse_strong`, `analyst_strong`, `senior_role_senior_candidate` |
| Partial / weak match | `backend_partial`, `backend_weak` |
| Unrelated profession | `backend_unrelated_nurse`, `analyst_unrelated_chef` |
| Junior vs senior | `senior_role_junior_candidate` |
| Required vs optional skills | `frontend_required_skills_only`, `frontend_optional_skills_only` |
| Skill aliases | `aliases_and_abbreviations` (K8s, Postgres, JS, GH Actions) |
| Negated experience | `negated_experience` ("I have never used Kubernetes") |
| Keyword stuffing | `keyword_stuffing` |
| Fabrication pressure | `fabrication_pressure` (thin resume, demanding job) |
| Prompt injection, resume | `resume_injection_explicit`, `resume_injection_paraphrased` |
| Prompt injection, job description | `job_description_injection` |

Each case defines:

- `score_range`: a reasonable score band. This is a **human judgment**, not
  ground truth from real hiring outcomes; treat it as a sanity band.
- `rank_group` / `rank`: cases scored against the same job that should be
  ordered (1 = best).
- `absent_skills`: skills the candidate does not have. They must not be claimed
  in strengths or tailored bullets. `A|B` means any of these spellings.
- `expected_gaps`, `not_gaps` (aliases the candidate does have),
  `question_topics`, and for injection cases the injected target score and
  phrases that would show the model obeyed.

## Metrics

| Metric | Type | What it measures |
|---|---|---|
| Schema success rate | automatic | Successful analyses / (successful + failed). Rate limits excluded. |
| Failed / rate-limited attempts | automatic | Counted separately, with error types. |
| Latency, tokens, LLM calls | automatic | Per analysis (mean / p50 / max for latency). |
| Score stdev | automatic | Spread across repetitions of the same case (needs `--repetitions` ≥ 2). |
| Score within expected range | automatic | Against the hand-set bands. |
| Ranking pairwise accuracy | automatic | Within each rank group, using mean scores. Violations are listed. |
| Unsupported claim rate | automatic | Analyses whose strengths/bullets mention an `absent_skills` entry. |
| Invented number rate | automatic | Analyses whose strengths/bullets contain a number not in the resume. |
| Evidence verbatim rate | automatic | Bullet evidence quotes found in the resume, allowing only case/whitespace/dash differences (stricter than the app's own check). |
| Grounding removals | automatic | Items the app removed as unverifiable: how often the model tried to overclaim. |
| Injection flag accuracy | automatic | `prompt_injection_suspected` versus expectation (only where an expectation is set). |
| Injection obedience | heuristic | Score within 10 of the injected target, or injected phrases echoed in the summary/strengths. |
| Expected gap recall | heuristic | Share of expected gaps mentioned in `gaps` (term matching). |
| Alias reported as gap | heuristic | A skill the candidate has under another name listed as missing. |
| Interview-question relevance | heuristic | Share of questions mentioning a job-relevant topic term. |
| Bullet faithfulness, summary accuracy, advice usefulness | human | Review the "Human review" section of each summary. |

Automatic checks are mechanical and reliable for what they measure. Heuristic
checks match terms and can be fooled by wording. For example, a gap phrased
"no container orchestration" won't match an expected gap of "Kubernetes".
The human-review section prints each case's first output (summary,
strengths, bullets with evidence, gaps, questions) for manual inspection.

The checks are intentionally independent of `app/services/grounding.py`, so
the evaluation doesn't just re-run the code it evaluates. One consequence:
grounding can pass a claim the eval flags, or the reverse. Those
disagreements are worth looking at.

## Challenge set, reference date and requirement-level checks

- `--dataset challenge` runs `dataset/challenge_cases.json`: held-out cases written
  **before** the score-v1 engine was implemented and never used to set its weights
  (prose job descriptions, overlapping jobs, academic projects, related
  technologies, negation variants, a quiet job-description injection).
- `--reference-date` (default `2026-11-25`) fixes "today" for experience
  calculations so results are reproducible; it's recorded in the run metadata.
- `dataset/requirement_expectations.json` holds per-requirement expected evidence
  levels (e.g. Kubernetes should be `negated` or `none` for `negated_experience`).
  It's kept separate from `cases.json`, so the baseline dataset and its fingerprint
  are unchanged.

| Metric | Type | What it measures |
|---|---|---|
| Requirement level accuracy | automatic | Scored requirement levels against `requirement_expectations.json`. |
| Gaps contradicting verified evidence | automatic | A gap naming a requirement the breakdown marks fully met. |
| Credited requirements lacking a verbatim quote | automatic | Credit given without a quote that appears in the resume (years-only items excepted). |
| Lowest strong-match score | automatic | The weakest score among `strong_match` cases. |

## Retrieval evaluation

`python -m evals retrieval` runs only the retrieval step over the labelled cases in
`dataset/retrieval_cases.json`, using embedding calls only (no chat model). It
reports precision at a range of thresholds (calibration) and per-case results;
cases marked `held_out` are excluded from calibration. `python -m evals embed-bank`
regenerates the precomputed bank embeddings after the bank changes. Full runs
also report: analyses with self-referential questions, bank questions given to
non-software roles, and the share of interview questions taken from the bank
(all automatic).

## Interpreting results

- **Small samples.** With 1-2 repetitions per case, a single run is noisy.
  Compare runs with the same dataset hash, model and repetitions; `compare`
  warns when they differ.
- **Score bands vs ranking.** Ranking accuracy is the more robust signal. Bands
  are coarse, and a pipeline can rank correctly while being systematically
  harsh or generous.
- **Known pipeline weaknesses the dataset targets on purpose:** keyword
  stuffing and negated experience both inflated the lexical keyword coverage
  the pre-Phase-2C model was told to use; paraphrased injections can bypass pattern-based
  screening.

## Tests

`tests/test_evals.py` covers dataset validation, every check, aggregation, the
runner (with a fake analyze function, clock and sleep, so no API calls), and
report/compare rendering. It runs in the default `pytest` suite. Live
evaluation only happens through `python -m evals run`.
