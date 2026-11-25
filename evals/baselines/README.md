# Evaluation baselines

Committed reference runs for `python -m evals compare`. Routine run outputs go
to `evals/results/`, which is git-ignored; only deliberately chosen runs are
copied here.

| File | Kind | Cases × reps | Date (UTC) | App commit |
|---|---|---|---|---|
| `full_2026-11-25_b9a0f68.json` / `.md` | **Full baseline** (pre-Phase 2C scoring) | 18 × 1 = 18 analyses | 2026-11-25 10:26 | `b9a0f68` (clean tree) |
| `smoke_2026-11-25_695f23a.json` / `.md` | **Smoke**, not a complete baseline | 5 × 2 = 10 analyses | 2026-11-25 09:59 | `695f23a` |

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
