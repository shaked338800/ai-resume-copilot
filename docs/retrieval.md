# Interview-question retrieval

Code: `app/services/rag_service.py`, exposed to the model through the
`retrieve_interview_questions` tool (`app/services/tools.py`). The model still
decides when to call it and with which topics; the server adds the context.

## Question bank

`app/data/interview_questions.json` (v2): 107 curated questions. Each has an
`id`, `topic`, `domains` (backend, frontend, fullstack, ai_engineering, qa,
devops, security, or general), `seniority` (junior, mid, senior, any) and
`skills` (canonical names from `app/services/skills.py`).

- Questions must be generic. Earlier questions about "this resume analyzer",
  "this kind of service" or "a project like this" were rewritten, and a test
  forbids self-referential wording.
- The bank covers software roles only. Other professions (nursing, data
  analysis, culinary…) are **unsupported on purpose**: no bank questions are
  returned for them, and the model writes role-specific questions instead of
  receiving unrelated technical ones.

## Retrieval

1. **Role profile (Python, no LLM)** from the job title and parsed requirements:
   - domains: title keywords (e.g. "front-end", "platform engineer",
     "QA automation", "security"), plus any domain with at least 2 required
     skills (e.g. Django + PostgreSQL → backend). Full-stack also includes
     frontend and backend. A role with none of these is unsupported.
   - seniority: senior / staff / lead / principal in the title, or a required
     minimum of 5+ years → senior; junior / graduate / intern / entry-level →
     junior; otherwise mid.
   - demonstrated skills and skill gaps: from the deterministic part of
     score-v1 (the same evidence levels used for scoring).
2. **Filter** the bank to questions in the role's domains or `general`. Junior
   roles never get senior-only questions, and senior roles never get
   junior-only ones.
3. **Rank** by cosine similarity between the query (title, the model's topics,
   the candidate's skill gaps) and each question, plus a boost of
   `SKILL_MATCH_BOOST = 0.05` when a question's skill tags match the gaps,
   demonstrated skills or requested topics. The boost only reorders.
4. **Select**: similarity ≥ `RELEVANCE_THRESHOLD = 0.60`, at most
   `MAX_GENERAL = 2` general/behavioral questions, at most 5 in total.

If nothing qualifies, the tool returns no questions and a note telling the model
to write role-specific questions and mark them as generated.

### Threshold calibration

`python -m evals retrieval` evaluates 14 labelled cases
(`evals/dataset/retrieval_cases.json`). Five of them mirror the held-out
challenge set and are excluded from calibration. A retrieved question counts as
relevant if its topic or skill tags match the case's labels (a heuristic
label). On the 9 calibration cases, precision stayed at 1.0 for thresholds
0.50-0.60 and dropped at 0.62 (0.97) and 0.66 (0.88, with fewer than 3
questions for 2 roles). 0.60 is the highest threshold with no precision loss
that still returns at least 3 questions for every supported role. Unrelated
cross-domain pairs measured around 0.50.

## Embeddings

- Gemini `gemini-embedding-001` with **task types**: the bank uses
  `RETRIEVAL_DOCUMENT`, queries use `RETRIEVAL_QUERY` (asymmetric retrieval,
  which the model is trained for). Output dimensionality is reduced to 768.
- Gemini's free tier counts each embedded text as one request (100 per minute),
  so embedding the whole bank at every server start is not viable. The bank
  embeddings are **precomputed** into `app/data/interview_question_embeddings.json`
  (float16, base64, ~220 KB). The file carries a version key, a SHA-256 of
  the embedding model, task type, dimensionality and the exact question texts.
  A stale file is ignored (with an API fallback), and a unit test fails if the
  bank is edited without regenerating it:

  ```bash
  python -m evals embed-bank    # paced: batches of 50, ~1 minute apart
  ```

- Per request: one query embedding per tool call (usually one), cached in
  memory for repeated identical queries. Unsupported roles make no embedding
  call at all.

## Provenance

The model returns each interview question with a `source`: a bank id it
adapted, or `"generated"`. The server keeps a bank id only if the tool
returned that id in the same request, and drops self-referential questions.
The API adds `interview_question_details` (`question`, `source`:
`retrieved | generated`, `bank_id`); `interview_questions` remains a list of
strings.

## Limitations

- Relevance labels are heuristic (topic and skill tags) and the labelled set is
  small (14 cases).
- Domain detection relies on title keywords and the skill vocabulary. A
  software role with an unusual title and few known skills may be treated as
  unsupported (the model then writes questions).
- Data engineering and data analysis aren't covered by the bank yet.
- "Retrieved" means *adapted from* a bank question; the model may reword it.
