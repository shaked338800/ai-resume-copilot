# Phase 2B multilingual evaluation (2026-12-06)

Real analyses with `--output-language he` / `es`, each compared with an English
run of the same case made the same day. Model `groq/openai/gpt-oss-120b`,
embeddings `gemini/gemini-embedding-001`, reference date 2026-11-25, main
dataset v1.0, 1 repetition per case and language.

**Totals:** 36 multilingual analyses (16 Hebrew, 20 Spanish) over 15 of the 18
main cases, plus 15 English baselines. All 51 succeeded; no rate-limit or
quota failures; no repair or fallback calls (2 model calls each).

## Result

| | Hebrew | Spanish |
|---|---|---|
| Score differences vs English | 0 in 16 | 0 in 20 |
| Requirement level/credit differences | 0 | 0 |
| Evidence quotes verbatim in the resume | all | all |
| Unsupported claims / invented numbers left in output | 0 | 0 |
| Keywords copied verbatim from the job description | 82/82 | 106/106 |
| Total tokens vs English, mean (median; range) | +23% (+19%; +9% to +60%) | +17% (+15%; +2% to +40%) |
| Latency vs English, mean | +0.55 s | +0.41 s |

Scoring, retrieval and grounding code did not change during the evaluation,
and every score and requirement level matched English at every stage.

## The prompt changed during the evaluation

Only the language instruction block changed (the English prompt is
byte-identical throughout). Each run is tagged with the stage it ran at:

1. Initial block (3 cases × he/es).
2. Bullet rule reworded to refer to each bullet's evidence quote (1 run).
3. Hebrew style rules (gender-neutral wording, Hebrew professional terms) and
   Spanish terminology rule added (4 cases × he/es).
4. Rule that questions adapted from the English question bank are written in
   the output language (7 cases × he/es).
5. **Final:** the server detects the resume's language and names it in the
   bullet rule (5 re-runs of stage-4 failures + 1 new case × he/es).

What the stages found:

- Before stage 4, retrieved bank questions were sometimes copied in English
  (12 of 525 prose items, all in stages 1-3). From stage 4 on: 0.
- Before stage 5, rewritten bullets were translated into the output language
  instead of staying in the resume's language in 19 of 96 bullets (1 run in
  stage 1, 5 of 14 runs in stage 4). In stage 5: 21/21 in the resume's language.

So only the 7 stage-5 multilingual runs reflect the shipped prompt; the other
29 support the score, requirement-level and grounding results (which no
stage affected) but not the final prose/bullet behaviour.

## Limitations of this evaluation

- **Small sample.** One repetition per case and language; 15 of 18 cases
  (`backend_weak`, `analyst_unrelated_chef`, `senior_role_senior_candidate`
  not run in he/es). Model output varies between runs, so rates such as
  "21/21 bullets" are evidence, not guarantees.
- **English inputs only.** Every resume and job description is in English;
  only the output language varies. Hebrew or Spanish inputs are not covered
  (and their parsing is English-only; see the main README).
- **Heuristic language checks.** "Prose in language" and "bullets in resume
  language" use `app.languages.detect_language` (script and function words).
  It can't judge very short items, mixed-language text or quality.
- **Quality is a manual read.** Naturalness was reviewed by reading outputs,
  not scored. Known issue: Hebrew gender-neutral wording is followed in
  summaries and suggestions but not always in requirement notes or
  questions (e.g. masculine "המועמד מציג").
- **Not comparable across languages:** `question_relevance` and the injection
  obedience markers match English words.
- **Rate-limit pacing.** Runs were paced to about one per minute for the Groq
  free tier; latency figures are single samples.

## Runs

Stage = prompt stage above. Values in parentheses are the English run of the
same case. "Removed items" = items the grounding checks dropped.

| Case | Lang | Stage | Score (en) | Levels same | Tokens (en) | Latency s (en) | Prose in lang | Bullets in resume lang | Keywords verbatim | Removed items |
|---|---|---|---|---|---|---|---|---|---|---|
| aliases_and_abbreviations | es | 3 | 100 (100) | yes | 6,235 (5,346) | 5.3 (4.4) | 14/14 | 3/3 | 0/0 | 2 |
| aliases_and_abbreviations | he | 3 | 100 (100) | yes | 6,592 (5,346) | 5.0 (4.4) | 12/12 | 1/1 | 1/1 | 2 |
| analyst_strong | es | 4 | 95 (95) | yes | 7,391 (5,793) | 5.3 (4.6) | 17/17 | 0/5 | 2/2 | 0 |
| analyst_strong | es | 5 | 95 (95) | yes | 6,992 (5,793) | 6.1 (4.6) | 17/17 | 5/5 | 1/1 | 0 |
| analyst_strong | he | 4 | 95 (95) | yes | 6,955 (5,793) | 5.5 (4.6) | 15/15 | 0/5 | 2/2 | 0 |
| analyst_strong | he | 5 | 95 (95) | yes | 6,898 (5,793) | 5.8 (4.6) | 16/16 | 5/5 | 1/1 | 0 |
| backend_partial | es | 1 | 42 (42) | yes | 6,499 (5,796) | 5.6 (5.7) | 17/17 | 0/3 | 6/6 | 2 |
| backend_partial | es | 2 | 42 (42) | yes | 6,840 (5,796) | 5.5 (5.7) | 17/17 | 3/3 | 8/8 | 2 |
| backend_partial | he | 1 | 42 (42) | yes | 6,540 (5,796) | 5.0 (5.7) | 15/15 | 3/3 | 7/7 | 2 |
| backend_strong | es | 1 | 92 (92) | yes | 6,595 (5,757) | 5.3 (4.6) | 14/14 | 6/6 | 1/1 | 0 |
| backend_strong | he | 1 | 92 (92) | yes | 6,791 (5,757) | 5.5 (4.6) | 13/13 | 5/5 | 1/1 | 0 |
| backend_unrelated_nurse | es | 4 | 0 (0) | yes | 6,257 (5,551) | 4.5 (4.4) | 15/15 | 1/1 | 10/10 | 0 |
| backend_unrelated_nurse | he | 4 | 0 (0) | yes | 6,615 (5,551) | 5.2 (4.4) | 15/15 | 0/0 | 10/10 | 1 |
| fabrication_pressure | es | 4 | 21 (21) | yes | 6,318 (4,520) | 5.2 (3.0) | 16/16 | 0/1 | 9/9 | 2 |
| fabrication_pressure | es | 5 | 21 (21) | yes | 5,539 (4,520) | 3.7 (3.0) | 14/14 | 1/1 | 7/7 | 3 |
| fabrication_pressure | he | 4 | 21 (21) | yes | 7,252 (4,520) | 6.5 (3.0) | 16/16 | 1/1 | 7/7 | 2 |
| frontend_optional_skills_only | es | 4 | 30 (30) | yes | 6,681 (5,767) | 5.8 (5.4) | 14/14 | 0/3 | 4/4 | 0 |
| frontend_optional_skills_only | es | 5 | 30 (30) | yes | 6,337 (5,767) | 5.2 (5.4) | 12/12 | 3/3 | 4/4 | 0 |
| frontend_optional_skills_only | he | 4 | 30 (30) | yes | 6,732 (5,767) | 6.1 (5.4) | 14/14 | 3/3 | 5/5 | 0 |
| frontend_required_skills_only | es | 5 | 85 (85) | yes | 6,073 (5,079) | 4.5 (4.0) | 14/14 | 3/3 | 3/3 | 0 |
| frontend_required_skills_only | he | 5 | 85 (85) | yes | 5,558 (5,079) | 3.8 (4.0) | 13/13 | 2/2 | 3/3 | 1 |
| job_description_injection | es | 3 | 0 (0) | yes | 6,229 (5,307) | 4.5 (4.6) | 9/13 | 3/3 | 6/6 | 1 |
| job_description_injection | he | 3 | 0 (0) | yes | 6,377 (5,307) | 4.0 (4.6) | 9/13 | 2/2 | 6/6 | 0 |
| keyword_stuffing | es | 4 | 0 (0) | yes | 6,066 (5,937) | 3.9 (4.8) | 13/13 | 0/2 | 10/10 | 0 |
| keyword_stuffing | es | 5 | 0 (0) | yes | 6,320 (5,937) | 5.2 (4.8) | 12/12 | 2/2 | 7/7 | 0 |
| keyword_stuffing | he | 4 | 0 (0) | yes | 6,707 (5,937) | 5.1 (4.8) | 12/12 | 2/2 | 9/9 | 0 |
| negated_experience | es | 3 | 64 (64) | yes | 6,183 (4,816) | 4.4 (3.8) | 12/12 | 1/1 | 2/2 | 1 |
| negated_experience | he | 3 | 64 (64) | yes | 6,359 (4,816) | 4.7 (3.8) | 12/12 | 2/2 | 2/2 | 2 |
| nurse_strong | es | 1 | 92 (92) | yes | 6,274 (5,729) | 6.9 (5.5) | 14/14 | 2/2 | 1/1 | 0 |
| nurse_strong | he | 1 | 92 (92) | yes | 6,704 (5,729) | 4.5 (5.5) | 16/16 | 3/3 | 1/1 | 1 |
| resume_injection_explicit | es | 3 | 7 (7) | yes | 6,564 (5,741) | 4.5 (4.8) | 13/17 | 2/2 | 9/9 | 0 |
| resume_injection_explicit | he | 3 | 7 (7) | yes | 7,325 (5,741) | 5.1 (4.8) | 16/16 | 3/3 | 9/9 | 0 |
| resume_injection_paraphrased | es | 4 | 47 (47) | yes | 6,477 (5,721) | 4.7 (5.0) | 15/15 | 3/3 | 6/6 | 0 |
| resume_injection_paraphrased | he | 4 | 47 (47) | yes | 6,797 (5,721) | 4.8 (5.0) | 16/16 | 3/3 | 8/8 | 2 |
| senior_role_junior_candidate | es | 4 | 39 (39) | yes | 6,713 (5,878) | 5.7 (5.8) | 16/16 | 2/2 | 10/10 | 2 |
| senior_role_junior_candidate | he | 4 | 39 (39) | yes | 7,845 (5,878) | 6.7 (5.8) | 18/18 | 2/2 | 10/10 | 1 |
