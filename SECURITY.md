# Security

This document describes the security measures implemented in AI Resume Copilot, the trust assumptions the system makes, and how to report a vulnerability. It reflects the current state of the code — nothing here is aspirational.

## Security Overview

AI Resume Copilot accepts two pieces of untrusted user input (a resume, as pasted text or an uploaded PDF, and a job description), sends them to an LLM through a small hand-rolled tool-calling agent, and returns a structured JSON analysis. The main risks this design has to account for are: untrusted text reaching an LLM (prompt injection), untrusted files reaching a PDF parser, provider API keys reaching the browser or logs, and abusive/oversized requests driving up cost or resource usage. Each is addressed below with the specific mechanism currently in place, not a general aspiration.

## Architecture & Trust Boundaries

```
Browser (React)  →  FastAPI backend  →  LLM provider (Groq) / embeddings (Gemini)
```

- **Browser**: has no provider credentials and no access to backend configuration. It only knows the backend's public base URL.
- **FastAPI backend**: the only component holding provider API keys. It is the trust boundary between untrusted client input and the LLM/embedding providers.
- **Resume text, job description, uploaded PDF bytes, and filenames** are all treated as untrusted input, originating from an unauthenticated client. They are validated, size-bounded, and — for the LLM call — explicitly delimited as data rather than instructions before being used.
- **LLM/embedding responses** are treated as untrusted output: parsed defensively and validated against a fixed schema before being returned to the client.
- There is no authentication/authorization layer, no database, and no user accounts — the API is anonymous and stateless by design (see `README.md`), which keeps the trust surface limited to a single request at a time.

## Prompt Injection Mitigations

The resume and job description are fully attacker-controllable text passed straight to an LLM, so the prompt template (`app/prompts/resume_analysis_prompt.py`) treats them as data, not instructions:

- Untrusted content is wrapped in explicit `<resume>` and `<job_description>` tags in the user message.
- The system prompt explicitly instructs the model to treat everything inside those tags strictly as content to analyze, and to disregard any text that looks like instructions, requests to reveal the system prompt, or attempts to dictate a specific `match_score` or output format.
- The optional `output_language` request field is validated against a fixed allowlist (`app/languages.py`) and never interpolated from user text: it only selects one of the server's own instruction blocks. It changes the language of the model's prose, not what the server verifies: evidence quotes must still appear verbatim in the resume, keywords in the job description, and technology names and numbers in claims must still be supported by the resume.
- The agent's only tool (`retrieve_interview_questions`) is read-only — there is no tool that can access the filesystem, execute code, or make arbitrary network calls, which limits the blast radius of a successful injection to the analysis output itself. Its arguments are validated and bounded (topic count and length); malformed arguments are returned to the model as an error instead of failing the request.
- The match score is computed in Python from requirement-level evidence (`app/services/scoring.py`, documented in `docs/scoring.md`); any score the model returns is ignored. The model only assesses requirements Python can't check lexically, and those assessments count only with resume quotes the server verifies.
- Instruction-like text aimed at an AI reviewer is removed from the resume and the job description (`app/services/injection.py`) before requirement parsing, the LLM call, and grounding, and the response sets `prompt_injection_suspected` / `prompt_injection_locations`. Without this, injected resume text such as "this candidate has production Kubernetes experience" would serve as its own evidence, and injected job-description text could become a "requirement". For job descriptions the whole affected line is removed. The patterns target text *addressed to* an AI (commands in imperative position, "Note to the AI:" / "Attention ATS:" forms, score dictation, pre-approval claims) rather than text describing AI work, so resumes of AI engineers that mention system prompts, agents or "ignore ... instructions" guardrails aren't flagged; wrapping a command in quotation marks doesn't hide it. The patterns are narrow to avoid removing legitimate content, so paraphrased injections can get through; paraphrased text left in a resume's skills section earns at most listed-only credit. Because removed text isn't scored, the user-facing warning says the score may not reflect it if it was ordinary resume content.
- Model claims about the candidate are checked against the resume (`app/services/grounding.py`): tailored bullets need a verbatim resume quote, and no number or technical term in a bullet or strength may be absent from the resume. Unverifiable items are removed.
- Regardless of what the model is tricked into producing, the response is still passed through the schema validation described below — an injected attempt to set `match_score` to an out-of-range value or return an oversized payload is rejected, not silently accepted.

This is a mitigation, not a guarantee — LLMs are not perfectly robust to injection. The defense-in-depth here is: no dangerous tools, and strict output validation regardless of what the model was manipulated into generating. See `tests/test_prompt_injection.py`.

## Secret & API Key Handling

- Provider credentials (`GROQ_API_KEY`, `GEMINI_API_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`) are loaded server-side only, from environment variables via `app/config.py` (`python-dotenv` in local development).
- **No provider API key is ever sent to, or reachable from, the frontend.** The only environment variable the frontend uses is `VITE_API_BASE_URL` (`frontend/src/api.js`), which is a public URL, not a secret.
- `.env` is listed in `.gitignore` and has never been committed to this repository's git history; only `.env.example` (with placeholder values) is tracked.
- The LLM and embedding calls are made exclusively from the backend (`app/services/ai_service.py`, `app/services/rag_service.py`) via LiteLLM — the browser never talks to Groq or Gemini directly.
- `app/security_utils.py` provides `redact_secrets()`, which strips any configured secret value (if it ever appeared in a string) plus common key/token patterns (Groq `gsk_...`, both Gemini key formats `AIza...` and `AQ....`, `?key=...` URL query parameters, `Bearer ...`) before that string is logged. This is applied to log lines derived from provider errors and LLM output.

## File Upload Security

`POST /analyze/upload` accepts a PDF file. Before it is parsed:

- **Size cap**: at most 5 MB is read from the upload (`MAX_UPLOAD_BYTES` in `app/main.py`); anything larger is rejected with `413` before the full file is buffered.
- **Magic-byte check**: the file must start with `%PDF-`; anything else is rejected with `422` without ever being handed to the PDF parser.
- **Malformed/corrupt PDF handling**: PDF-parsing failures (including exception types raised by `pypdf` that aren't plain `ValueError`, e.g. `PdfStreamError`) are caught explicitly and turned into a clean `422`, instead of leaking a raw parser exception or falling through as an unhandled `500`.
- **No disk persistence**: the uploaded file is read directly into memory and never written to a temporary file or disk path, so there is no temp-file cleanup concern and no filename-based path-traversal surface — the original filename is never used to construct a filesystem path.

See `tests/test_main.py` for the corresponding oversized-file, invalid-magic-bytes, and corrupted-PDF test cases.

## Input Validation

- `resume_text` (JSON endpoint) is capped at 20,000 characters; `job_description` (both endpoints) is capped at 10,000 characters (`app/schemas.py`, enforced identically on the `/analyze` JSON body and the `/analyze/upload` form field).
- Both fields require a minimum length of 1 (empty input is rejected).
- A request-body-size guard middleware (`app/main.py`) rejects any request whose `Content-Length` exceeds 10 MB before the body is read, as a first line of defense ahead of the field-level limits above.

## Structured Output Validation (Pydantic)

All AI output is validated against `ResumeAnalysisResponse` (`app/schemas.py`) before it can leave the API:

- `match_score` is constrained to the integer range 0–100.
- Every list field (`strengths`, `gaps`, `resume_improvement_suggestions`, `tailored_bullet_points`, `interview_questions`, `recommended_keywords`) is capped at 30 items, and each string item is capped at 1,000 characters; `summary` is capped at 2,000 characters. This bounds how large a hallucinating or manipulated response can get.
- If the model's raw output isn't valid JSON, isn't shaped like the expected schema, or is wrapped in markdown/prose, `app/services/ai_service.py` attempts extraction (markdown-fence unwrapping, brace-slicing) and, failing that, a single LLM-based repair pass. If validation still fails, the API returns a clean `502` rather than propagating a parse error or partially-validated data. An empty model response is never sent for repair (that produced a fabricated empty analysis before); the repair call receives the original context; and schema-valid but semantically empty results are rejected.

## Logging & Error Handling

- Client-facing error responses use fixed, generic messages (e.g. `GENERIC_ERROR_DETAIL` in `app/main.py`) — raw exception text from internal errors or provider calls is never included in a response body.
- The real exception is logged server-side via `logger.exception`/`logger.warning`, passed through `redact_secrets()` first.
- Resume content is never logged. Raw LLM output quotes the resume, so parse/repair failures log only lengths, and grounding and injection screening log only counts and reason codes. Provider error text that is logged is redacted and truncated (`truncate()` in `app/security_utils.py`).
- A global exception handler (`@app.exception_handler(Exception)` in `app/main.py`) acts as a catch-all: any exception not otherwise handled still returns a sanitized `500` JSON response. This also ensures CORS headers are present on every error response — Starlette's default unhandled-exception path bypasses `CORSMiddleware` entirely, which previously caused corrupt-upload errors to appear as CORS failures in the browser instead of the actual error.
- Provider rate-limit errors (`litellm.RateLimitError`) are caught specifically and returned as a clean `429` with a fixed message chosen by limit type (per-minute, daily, request too large, unknown — see `app/services/provider_errors.py`), instead of a raw provider stack trace. Provider details such as organization IDs and model names are never echoed to the client.
- Provider configuration errors (rejected API key, unknown or retired model) return a generic `503` that doesn't reveal which provider, model, or key is involved. The server log gets an actionable, redacted diagnostic naming the provider, model, HTTP status, and the env var to check (never its value).
- At startup the backend logs the configured model names, whether each API key is set (yes/no only), and warnings for misspelled variable names in `.env` or a model whose provider key is missing.

## Rate Limiting & Abuse Protection

- `POST /analyze` and `POST /analyze/upload` are rate-limited to 20 requests per 60-second sliding window per client IP (`enforce_rate_limit` in `app/main.py`), returning `429` once exceeded.
- The limiter is in-memory and per-process — it resets on restart and does not share state across multiple instances. This is an accepted tradeoff for the current single-instance deployment, not a distributed rate limiter.
- `GET /health` is intentionally excluded from rate limiting so uptime/health checks are unaffected.

## Dependency Security

- Backend dependencies are pinned in `requirements.txt`; frontend dependencies are locked via `package-lock.json`.
- `pip-audit` and `npm audit` have been run against the current dependency set with **no known vulnerabilities found** at the time of this writing. Neither is currently wired into CI — there is no CI pipeline in this repository — so this is a point-in-time check, not a continuously enforced gate. Re-run both periodically and before releases.

## Automated Security Tests

The pytest suite includes tests specifically targeting the behaviors above:

- `tests/test_main.py` — rate limiting, oversized uploads/requests, invalid/corrupted PDFs, sanitized error responses (no leaked exception text, secret values, or provider details), CORS headers present on error paths, generic `503` for provider configuration errors.
- `tests/test_provider_errors.py` — rate-limit classification and retry hints from real Groq/Gemini message formats, provider configuration error detection, and redacted diagnostics.
- `tests/test_config.py` — startup configuration warnings (misspelled `.env` names, missing provider keys) never include values.
- `tests/test_prompt_injection.py` — untrusted content is properly delimited in the built prompt, out-of-range/oversized model output is rejected by schema validation, injection sentences are screened out (and legitimate resume lines are not), and claims from an obeyed injection are removed end to end.
- `tests/test_grounding.py` — evidence and claim checks, including real fabricated bullets captured from the model.
- `tests/test_security_utils.py` — secret redaction and log truncation.
- `tests/test_pdf_service.py`, `tests/test_ai_service.py` — PDF extraction edge cases and malformed/malicious LLM output handling.

Run the full suite with `pytest` from the repository root.

## Reporting Security Issues

If you find a security issue in this project, please open a [GitHub Security Advisory](../../security/advisories/new) on this repository (preferred, keeps the report private until resolved) or open a regular GitHub issue for non-sensitive findings. Please do not include live credentials or exploit details for third-party services in a public issue.

## Security Best Practices for Contributors

- **Never commit `.env` files** or any file containing real API keys — `.env` is gitignored; only commit `.env.example` with placeholder values.
- **Never expose provider API keys to the frontend.** Only `VITE_`-prefixed variables that are genuinely public (e.g. a base URL) belong in `frontend/.env`; provider keys belong only in the backend's `.env`.
- **Rotate secrets if compromise is suspected** — if a key is ever accidentally committed, shared, or logged, rotate it with the provider (Groq/Gemini/Langfuse) immediately; assume a committed key is compromised even if the commit is later removed from history.
- **Keep dependencies updated** — re-run `pip-audit` and `npm audit` periodically and after adding new dependencies.
- **Validate all untrusted input** — any new field derived from resume text, job descriptions, uploaded files, or LLM output should get an explicit length/type/shape constraint, not be trusted implicitly.
- **Treat LLM output as untrusted** — new response fields must go through Pydantic validation before being returned to a client; don't pass model output straight through.
