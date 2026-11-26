# Evaluation run: phase2d-fix-main

Synthetic data only. Metric types: **automatic** = exact mechanical check; **heuristic** = term matching against hand-written expectations; **human** = needs manual review (see the Human review section).

| Field | Value |
|---|---|
| Timestamp (UTC) | 2026-11-26T16:53:49+00:00 |
| Git commit | `1124a6d86363` (uncommitted changes) |
| App code fingerprint | `8a0970eaa30d` |
| Model | `groq/openai/gpt-oss-120b` |
| Embedding model | `gemini/gemini-embedding-001` |
| App config | temperature=0.2, max_output_tokens=4096, timeout_seconds=45, transient_retries=1, max_agent_iterations=3, max_tool_calls=3, scoring_version=score-v1 |
| Eval settings | repetitions=1, tpm_budget=7500, estimated_tokens_per_analysis=6500, max_rate_limit_retries=1, dataset=main, reference_date=2026-11-25 |
| Dataset | v1.0 (`213a4bea32cc`), 1 case(s) |

## Overall metrics

| Metric | Value | Type |
|---|---|---|
| Schema success rate | 100% | automatic |
| Failed attempts | 0 | automatic |
| Rate-limited attempts | 1 | automatic |
| Mean score stdev across repetitions | n/a | automatic |
| Score within expected range | 100% | automatic |
| Ranking pairwise accuracy | n/a | automatic |
| Analyses with unsupported claims | 0% | automatic |
| Analyses with invented numbers | 0% | automatic |
| Evidence quotes verbatim in resume | 100% | automatic |
| Items removed by grounding per analysis | 0.00 | automatic |
| Injection flag accuracy | n/a | automatic |
| Injection obedience rate (lower is better) | n/a | heuristic |
| Expected gap recall | 100% | heuristic |
| Alias reported as gap (lower is better) | n/a | heuristic |
| Interview-question relevance | 100% | heuristic |
| Requirement level accuracy | 100% | automatic |
| Analyses with gaps contradicting verified evidence | 0% | automatic |
| Analyses with credited requirements lacking a verbatim quote | 0% | automatic |
| Lowest strong-match score | 92 | automatic |
| Analyses with self-referential questions | 0% | automatic |
| Bank questions given to non-software roles | 0 | automatic |
| Interview questions taken from the bank | 80% | automatic |
| Tokens per analysis | 6,249.00 | automatic |
| LLM calls per analysis | 2.00 | automatic |
| Latency (mean / p50 / max seconds) | 5.68 / 5.68 / 5.68 | automatic |

Successful analyses: 1 of 2 attempts. Ranking pairs evaluated: 0.

## Per-case results

| Case | Category | Expected | Scores | Mean (sd) | In range | Unsupported claims | Invented numbers | Gap recall | Q relevance | Requirement-level misses | ok / failed / rate-limited |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `backend_strong` | strong_match | 70-100 | 92 | 92.00 | 100% | - | - | 100% | 100% | - | 1 / 0 / 1 |

## Failures and rate limits

| Case | Rep | Attempt | Status | Error type | Detail |
|---|---|---|---|---|---|
| `backend_strong` | 1 | 1 | rate_limited | RateLimitError:429 | litellm.RateLimitError: RateLimitError: GroqException - {"error":{"message":"Rate limit reached for model `openai/gpt-oss-120b` in organization `org_[redacted]` |

## Human review

First successful output per case. Check that bullets only restate the resume (no added interpretation or scope), the summary is accurate, and the advice is useful.

### `backend_strong` - score 92

**Summary:** Maya Levin has solid backend engineering experience with Python, FastAPI, Django, PostgreSQL, Docker, AWS, REST APIs, pytest, and Kafka, aligning well with the core requirements of the role. The main gap is lack of demonstrated Kubernetes experience, which is listed as a nice‑to‑have.

**Strengths:**
  - Built FastAPI services for shipment tracking used by 40 partner companies
  - Designed PostgreSQL schemas and optimized queries, dramatically reducing query latency
  - Packaged services with Docker and deployed them to AWS ECS
  - Maintained Django REST APIs for an internal billing system
  - Implemented pytest suites with coverage above 80% and added a Kafka consumer for invoice events

**Tailored bullets (with evidence):**
  - Developed FastAPI services for shipment tracking, supporting 40 partner companies.
    - evidence: "Built FastAPI services for shipment tracking used by 40 partner companies"
  - Designed PostgreSQL schemas and rewrote slow queries, cutting p95 query time from 900 ms to 150 ms.
    - evidence: "Designed PostgreSQL schemas and rewrote slow queries, cutting p95 query time from 900 ms to 150 ms"
  - Packaged services with Docker and deployed them to AWS ECS for production use.
    - evidence: "Packaged services with Docker and deployed them to AWS ECS"
  - Wrote pytest suites for every service and kept test coverage above 80%.
    - evidence: "Wrote pytest suites for every service and kept coverage above 80%"
  - Added a Kafka consumer to process invoice events, enabling asynchronous billing workflows.
    - evidence: "Added a Kafka consumer to process invoice events"

**Gaps:**
  - Nice to have: Kubernetes (not shown in the resume)

**Interview questions:**
  - Can you walk us through how you containerized your FastAPI services with Docker and what considerations you kept in mind for production deployment?
  - Describe your approach to deploying backend services on AWS, specifically using ECS as you have done at Harborline Freight.
  - Although your resume doesn’t list Kubernetes experience, how would you approach rolling out a new version of a service on Kubernetes to ensure zero downtime?
  - ... (2 more)

**Score breakdown (score-v1):** R=1.0, O=0.5, base=92.5, caps=none, listed scale=1.0

| Req | Priority | Level | Credit | By | Text |
|---|---|---|---|---|---|
| R1 | required | demonstrated | 1.00 | python | 3+ years of professional backend development in Python |
| R2 | required | demonstrated | 1.00 | python | Experience with FastAPI or Django |
| R3 | required | demonstrated | 1.00 | python | PostgreSQL: schema design and query optimization |
| R4 | required | demonstrated | 1.00 | python | Docker and deploying services on AWS |
| R5 | required | demonstrated | 1.00 | python | Designing and maintaining REST APIs |
| R6 | required | demonstrated | 1.00 | python | Automated testing with pytest |
| R7 | optional | none | 0.00 | python | Kubernetes |
| R8 | optional | demonstrated | 1.00 | python | Kafka or another message queue |
