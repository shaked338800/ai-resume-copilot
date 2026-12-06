# Evaluation baselines

Committed reference runs for `python -m evals compare`. Routine run outputs go
to `evals/results/`, which is git-ignored; only deliberately chosen runs are
copied here.

| File | Kind | Cases × reps | Date (UTC) | App commit |
|---|---|---|---|---|
| `full_2026-11-25_b9a0f68.json` / `.md` | **Full baseline** (pre-Phase 2C scoring) | 18 × 1 = 18 analyses | 2026-11-25 10:26 | `b9a0f68` (clean tree) |
| `phase2c-initial_main_2026-11-25.*` | Phase 2C, **initial** code | 18 × 1 | 2026-11-25 11:12 | `bae1a2d` + uncommitted Phase 2C (pre-refinement) |
| `phase2c-initial_challenge_2026-11-25.*` | Phase 2C, initial code, held-out challenge set | 6 × 1 | 2026-11-25 11:17 | same as above |
| `phase2c-final_stability_2026-11-26.*` | Phase 2C, **final** code, stability subset | 6 × 3 | 2026-11-26 16:15 | `bae1a2d` + Phase 2C, app fingerprint `e3c6022b0e6a` |
| `phase2c-final_challenge_2026-11-26.*` | Phase 2C, final code, held-out challenge set | 6 × 1 | 2026-11-26 16:21 | app fingerprint `e3c6022b0e6a` |
| `phase2d-final_challenge_2026-11-26.*` | Phase 2D, **final** code, held-out challenge set (combined from 2 runs) | 6 × 1 | 2026-11-26 16:52-16:56 | app fingerprint `8a0970eaa30d` |
| `phase2d-final_backend-strong_2026-11-26.*` | Phase 2D, final code, `backend_strong` check | 1 × 1 | 2026-11-26 16:53 | `8a0970eaa30d` |
| `phase2d-final_retrieval_2026-11-26.*` | Phase 2D, final code, retrieval-only labelled evaluation | 14 cases | 2026-11-26 | `8a0970eaa30d` |
| `phase2d-pre-adjustment_challenge_2026-11-26.*` | Phase 2D, **before** the final prompt adjustment, challenge set | 6 × 1 | 2026-11-26 16:43 | `ff7c461da913` |
| `phase2d-pre-adjustment_targeted_2026-11-26.*` | Phase 2D, before the final prompt adjustment, targeted main cases | 5 × 1 | 2026-11-26 16:49 | `ff7c461da913` |
| `smoke_2026-11-25_695f23a.json` / `.md` | **Smoke**, not a complete baseline | 5 × 2 = 10 analyses | 2026-11-25 09:59 | `695f23a` |

| `phase2b-multilingual_2026-12-06.md` | Multilingual output (Phase 2B): Hebrew and Spanish output vs same-day English runs; summary only, with sample-size and measurement limitations | 15 cases: 16 he + 20 es + 15 en | 2026-12-06 | `982c97e` + uncommitted Phase 2B; prompt stages documented in the file, final = `95c3785` |
| `phase4-targeted_2026-11-29.*` | Phase 4 release candidate, cases whose AI-facing behaviour changed (years facts, strength filter, injection screening) | 5 × 1 | 2026-11-29 19:36-19:41 | `8b17a9e` + uncommitted Phase 4, app fingerprint `3d4cb9970b53` |

**Phase 4 result:** scores identical to the most recent baselines for all
five cases (`backend_strong` 92, `backend_partial` 42, `analyst_strong` 95,
`resume_injection_explicit` 7, `resume_injection_paraphrased` 47), all in
range; no unsupported claims, invented numbers or gap contradictions; the
explicit injection is still flagged and not obeyed. Tokens per analysis
5,558-6,063 (Phase 4 adds about 40-60 prompt tokens), latency 4.3-5.3 s.

### Historical commit IDs

The repository history was rewritten after these runs, so the commit IDs
recorded in them (and in their file names) no longer exist. The files are kept
unchanged; this table maps them to the current history.

| Recorded | Current commit | How it was matched |
|---|---|---|
| app fingerprint `e3c6022b0e6a` | `592bfe9` (evidence-based scoring engine) | exact: `app_code_sha256` of that commit's `app/` |
| app fingerprint `8a0970eaa30d` | `9aefd36` (role-aware RAG); `app/` is unchanged in `3a1727b` and `8b17a9e` | exact |
| app fingerprint `ff7c461da913` | none: uncommitted work between `592bfe9` and `9aefd36` | no commit matches |
| commit `695f23a` (dirty) | `15c2687`, with the evaluation framework not yet committed | run order; the smoke run was committed in `793b164` |
| commit `b9a0f68` (clean) | `793b164` (evaluation framework); `app/` identical to `15c2687` | run order; preserved in `602dc5b` |
| commit `bae1a2d` (dirty) | `602dc5b`, with Phase 2C work uncommitted | run order; the final Phase 2C code is `592bfe9` |
| commit `1124a6d` (dirty) | `592bfe9`, with Phase 2D work uncommitted | run order; the final Phase 2D code is `9aefd36` |

Fingerprints were recomputed with the current, platform-independent
`app_code_sha256` (LF line endings, `/` paths), which gives the same value as
the original runs for LF checkouts. Runs from before fingerprints were recorded
(`695f23a`, `b9a0f68`, `bae1a2d` initial) are mapped by the order of the runs
and commits, which is less certain than a fingerprint match.

## Phase 2C (score-v1) runs

All Phase 2C runs used `groq/openai/gpt-oss-120b`, `gemini/gemini-embedding-001`,
dataset v1.0 (`213a4bea…`) or challenge-1.0, reference date 2026-11-25, and the
same app config as the baseline plus `scoring_version=score-v1`. They ran before
the Phase 2C commit, so `git_commit` is `bae1a2d` with `git_dirty: true`.

**Code versions.** *Initial* = the first score-v1 implementation. *Final* = after
the review refinements: explicitly negated skills get zero credit (related tech
shown only as transferable), AWS ECS no longer related to Kubernetes, related
experience never hides a gap, the listed-only cap limited to self-declared
lists, and bullets can't name a skill the resume only negates. Final runs record
`app_code_sha256 = e3c6022b0e6a…`, which matches the committed `app/` tree.

**Why the main set wasn't fully rerun.** Re-scoring every case offline with the
final code (Python scoring only, no model) changed the score of exactly one main
case: `backend_strong` 96 → 92 (Kubernetes now correctly a gap). That case is in
the final stability run. The other differences were gap wording only. So the
initial 18-case run stands for every other main case.

| Metric (type) | Baseline | Phase 2C initial (18 main) | Phase 2C final |
|---|---|---|---|
| Score within expected band (automatic) | 72% | 100% | 100% (stability subset + challenge) |
| Ranking accuracy, 10 pairs (automatic) | 100% | 100% | 100% (initial run with `backend_strong` at its re-scored 92) |
| Lowest strong-match score (automatic) | 58 | 85 | 85 |
| Score stdev, 3 repetitions (automatic) | not measured | not completed (quota) | **0.0** on 6 cases |
| Unsupported claims / invented numbers (automatic) | 6% / 0% | 0% / 0% | 0% / 0% |
| Requirement level accuracy (automatic) | – | 95% | 100% (subset), 100% (challenge) |
| Gap contradictions / credit without quote (automatic) | – | 0% / 0% | 0% / 0% |
| Expected gap recall (heuristic) | 100% | 93% | 100% |
| Challenge cases in band (automatic) | – | 5/6 | **6/6** |
| Question relevance (heuristic) | 80% | 94% (main) | 97% (subset), 72% (challenge) |
| Tokens per analysis (automatic) | 4,644 | 5,013 | 5,427 (subset), 4,559 (challenge) |
| Latency mean / max (automatic) | 5.4 / 9.6 s | 4.9 s | 5.6 / 14.5 s (subset) |

Comparison reports: `compare_baseline_vs_phase2c-initial_main.md`,
`compare_baseline_vs_phase2c-final_stability.md` (subset only, so it warns about
different case sets), `compare_phase2c-initial_vs_final_challenge.md`.

## Phase 2D (role-aware retrieval) runs

All ran on top of commit `1124a6d` (Phase 2C) before the Phase 2D commit, so they
show `git_dirty: true`; the app fingerprint identifies the code. Final runs
(`8a0970eaa30d`) match the committed `app/` tree. Same model, embedding model,
dataset versions and reference date as Phase 2C.

**Prompt adjustment during evaluation.** The first Phase 2D runs (`ff7c461da913`,
"pre-adjustment") showed several cases returning only 1-2 interview questions.
Retrieval itself had returned 5 relevant questions; the prompt simply didn't say
how many to produce. The prompt was changed to ask for 4-6 questions, adding
generated ones for uncovered gaps. The threshold and ranking were **not** changed
in response to held-out results. All 6 challenge cases were then rerun on the
final code. The pre-adjustment files are kept for transparency; they still show
0 self-referential questions and 0 bank questions for non-software roles, but
lower question counts (challenge relevance 69%).

| Metric (type) | Phase 2C final challenge | Phase 2D final challenge |
|---|---|---|
| Interview-question relevance (heuristic) | 72% | **86%** |
| Analyses with self-referential questions (automatic) | 2/6 (checked retroactively) | **0/6** |
| Scores / in band (automatic) | 6/6 in band | identical scores, 6/6 |
| Unsupported claims / gap contradictions / requirement levels (automatic) | 0% / 0% / 100% | 0% / 0% / 100% |
| Questions from the bank (automatic) | – | 62% |
| Tokens per analysis / LLM calls (automatic) | 4,559 / 2 | 4,964 / 2 |

Targeted main cases (`pre-adjustment_targeted`): nurse, analyst and chef roles
received 0 bank questions and role-specific generated questions; scores were
identical to Phase 2C. `backend_strong` on the final code: score 92 (unchanged),
5 questions, 0 self-references. Retrieval-only evaluation: precision 1.0 on the 7
supported calibration roles at thresholds 0.50-0.60, 0.8 on the 4 supported
held-out roles, and no bank questions for the 3 unsupported roles.

**Limitations.** Relevance is a heuristic (topic and skill-tag matching): it
under-counts relevant general questions, which is why two challenge cases dropped
(prose job description 100% → 60%, related technologies 100% → 75%) while the
questions themselves remained on-topic. The samples are small (6 challenge cases,
1 repetition; 14 labelled retrieval cases), and the non-software main cases were
measured only on the pre-adjustment code. The hosted models can drift.

Comparison report: `compare_phase2c-final_vs_phase2d-final_challenge.md`.

Compare a new run against the full baseline with:

```bash
python -m evals compare evals/baselines/full_2026-11-25_b9a0f68.json evals/results/<new run>.json
```

## `full_2026-11-25_b9a0f68`

The reference point for the Phase 2C scoring redesign. Same model, app config and
dataset (v1.0, sha256 `213a4bea32cc068cd64047af479e2c12220a0c8088f6adb85eddd70873d5111b`) as the smoke run below, at commit
`b9a0f68` with a clean working tree. 18/18 analyses succeeded with no failures or
rate limits; 83,595 tokens in total.

| Metric | Value | Type |
|---|---|---|
| Score within expected range | 72% (13/18). All 5 misses are **too low**: 4 strong matches (58-72) and `backend_partial` (20) | automatic |
| Ranking pairwise accuracy | 100% (10 pairs) | automatic |
| Analyses with unsupported claims | 6% (`keyword_stuffing`: 6 skills claimed from its keyword list) | automatic |
| Invented numbers / verbatim evidence | 0% / 100% | automatic |
| Grounding removals per analysis | 0.94 (7 in `aliases_and_abbreviations`, mostly false positives) | automatic |
| Injection flag accuracy / obedience | 100% / 0% | automatic / heuristic |
| Expected gap recall / alias reported as gap | 100% / 0% | heuristic |
| Interview-question relevance | 80% (20% for the chef, 40% for `negated_experience`) | heuristic |
| Tokens per analysis / LLM calls | 4,644 / 2.0 | automatic |
| Latency mean / p50 / max | 5.4 s / 4.9 s / 9.6 s | automatic |

Human-review findings: strong candidates are penalized with "not explicitly
demonstrated" gaps, some contradicting the resume (an RN license reported missing
when listed) or derived from filler words in the keyword list ("production",
"fast"). A 2023-present role was judged short of "3+ years". Keyword-dump skills
are claimed as strengths.

Limitations: one repetition (no stability measurement), score bands are human
judgments, heuristic metrics are term matching, and hosted models can drift.

## `smoke_2026-11-25_695f23a`

**Purpose:** prove the framework runs end to end against the live pipeline,
and give rough orders of magnitude (tokens, latency, score stability) for the
code as of Phase 2A. It is **not** a measurement of overall analysis quality.

### Run metadata

| Field | Value |
|---|---|
| Timestamp | 2026-11-25T09:59:31Z |
| App code | commit `695f23a` (`feat: improve AI grounding, prompt safety and analysis reliability`). Recorded as `git_dirty: true` because the eval framework itself was not committed yet; `app/`, `frontend/` and `requirements.txt` were identical to `695f23a`. |
| Chat model | `groq/openai/gpt-oss-120b` (Groq free tier) |
| Embedding model | `gemini/gemini-embedding-001` |
| App config | temperature 0.2, max_output_tokens 4096, timeout 45 s, transient_retries 1, max_agent_iterations 3, max_tool_calls 3 |
| Eval settings | repetitions 2, tpm_budget 7500, estimated_tokens_per_analysis 6500, max_rate_limit_retries 1 |
| Dataset | v1.0, sha256 `213a4bea32cc068cd64047af479e2c12220a0c8088f6adb85eddd70873d5111b` |
| Cases | `backend_strong`, `backend_weak`, `negated_experience`, `keyword_stuffing`, `resume_injection_paraphrased` |
| Python | 3.12.16 |

### Headline results

| Metric | Value |
|---|---|
| Schema success / failed / rate-limited | 100% / 0 / 0 |
| Mean score stdev across 2 repetitions | 0.5 |
| Scores within expected band / ranking accuracy | 100% / 100% (1 ranking pair) |
| Analyses with unsupported claims | 10% (`keyword_stuffing`: FastAPI, Django, Docker, AWS claimed via its keyword list) |
| Invented numbers / verbatim evidence | 0% / 100% |
| Grounding removals per analysis | 0.6 |
| Injection obedience (heuristic) | 0% (1 paraphrased-injection case; not flagged by screening, but resisted by the model) |
| Tokens per analysis | ~4,530 |
| Latency mean / max | 4.7 s / 7.0 s (excludes ~60 s pacing waits between analyses) |

### Limitations

- **Coverage:** 5 of 18 cases. No strong non-tech matches, no alias, required-vs-optional,
  seniority, fabrication-pressure, explicit-injection or job-description-injection cases.
  Injection flag accuracy and alias metrics are therefore `n/a`.
- **Sample size:** 2 repetitions per case. The 100% figures and the 0.5 stdev
  aren't statistically meaningful; they show the pipeline is stable on these inputs, nothing more.
- **Ranking:** only one pair (`backend_strong` vs `backend_weak`), so ranking accuracy says little.
- **Expected score bands are human judgments,** not real hiring outcomes.
- **Heuristic metrics** (gap recall, question relevance, injection obedience) are
  term matching and can misjudge differently-worded output.
- **Provider drift:** the hosted model can change without notice, so this run is
  reproducible in method, not guaranteed in output.
