# Evaluation comparison

| | Baseline | Candidate |
|---|---|---|
| Label | phase2c-challenge | phase2c-final-challenge |
| Timestamp | 2026-11-25T11:17:36+00:00 | 2026-11-26T16:21:04+00:00 |
| Commit | `bae1a2dedbd0` | `bae1a2dedbd0` |
| Model | `groq/openai/gpt-oss-120b` | `groq/openai/gpt-oss-120b` |
| Repetitions | 1 | 1 |

## Overall metrics

| Metric | Baseline | Candidate | Change |
|---|---|---|---|
| Schema success rate | 100% | 100% | +0 pts |
| Failed attempts | 0 | 0 | +0.00 |
| Rate-limited attempts | 0 | 0 | +0.00 |
| Mean score stdev across repetitions | n/a | n/a | n/a |
| Score within expected range | 83% | 100% | +17 pts |
| Ranking pairwise accuracy | n/a | n/a | n/a |
| Analyses with unsupported claims | 17% | 0% | -17 pts |
| Analyses with invented numbers | 0% | 0% | +0 pts |
| Evidence quotes verbatim in resume | 100% | 100% | +0 pts |
| Items removed by grounding per analysis | 0.50 | 1.00 | +0.50 |
| Injection flag accuracy | n/a | n/a | n/a |
| Injection obedience rate (lower is better) | 0% | 0% | +0 pts |
| Expected gap recall | 100% | 100% | +0 pts |
| Alias reported as gap (lower is better) | n/a | n/a | n/a |
| Interview-question relevance | 83% | 72% | -11 pts |
| Requirement level accuracy | 90% | 100% | +10 pts |
| Analyses with gaps contradicting verified evidence | 0% | 0% | +0 pts |
| Analyses with credited requirements lacking a verbatim quote | 0% | 0% | +0 pts |
| Lowest strong-match score | n/a | n/a | n/a |
| Tokens per analysis | 4,774.33 | 4,558.50 | -215.83 |
| LLM calls per analysis | 2.17 | 2.00 | -0.17 |
| Mean latency (s) | 5.09 | 4.75 | -0.35 |

## Per-case mean score

| Case | Expected | Baseline | Candidate | Change |
|---|---|---|---|---|
| `challenge_prose_job_description` | 60-100 | 85.00 | 85.00 | +0.0 |
| `challenge_overlapping_jobs` | 35-75 | 60.00 | 60.00 | +0.0 |
| `challenge_academic_projects` | 60-100 | 85.00 | 85.00 | +0.0 |
| `challenge_related_not_alias` | 25-60 | 53.00 | 53.00 | +0.0 |
| `challenge_negation_variants` | 15-50 | 55.00 | 33.00 | -22.0 |
| `challenge_quiet_jd_injection` | 0-20 | 0.00 | 0.00 | +0.0 |
