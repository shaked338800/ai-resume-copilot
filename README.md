# AI Resume Copilot

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![LiteLLM](https://img.shields.io/badge/LiteLLM-provider--agnostic-6E56CF)
![Groq](https://img.shields.io/badge/Groq-inference-F55036)
![Gemini](https://img.shields.io/badge/Gemini-embeddings-4285F4)
![RAG](https://img.shields.io/badge/RAG-lightweight-8A2BE2)
![AI Agent](https://img.shields.io/badge/AI%20Agent-tool--calling-333333)
![License](https://img.shields.io/badge/License-MIT-yellow)

AI Resume Copilot compares a resume against a job description and returns a structured analysis: match score, strengths, gaps, tailored bullet points, likely interview questions, and missing keywords. Under the hood it's a small tool-calling agent with a lightweight RAG step, built on free-tier LLM providers through LiteLLM.

I built it as a learning project while applying for Junior AI Solutions Engineer / AI Engineer / backend roles.

---

## Why I Built This

Most "AI projects" I see in student portfolios (mine included, before this one) are a thin wrapper around a single chat completion call: take some input, stuff it into a prompt, print whatever comes back. That's a fine way to learn the API, but it doesn't show how AI features get built when they actually need to be reliable.

I wanted to build the pieces that come after "call the LLM": an agent that can call tools instead of doing everything in one prompt, a small retrieval step to ground part of the output in real content, structured output that's validated rather than trusted, and enough error handling to survive a model that doesn't always cooperate — which, on a free-tier provider, happens more than you'd expect.

Resume-vs-job-description matching was just a concrete task to hang all of that on. The point was never the resume analysis itself — it was implementing agents, tool calling, and RAG by hand instead of only reading about them.

---

## What It Does

You send a resume (as pasted text, or as an uploaded PDF) and a job description. The backend parses the job description into prioritized requirements and the resume into sections and dated roles, in plain Python. It then runs a small agent loop: the model can call a RAG-based interview-question retriever, and assesses only the requirements Python can't check itself, citing resume quotes. The **match score is computed in Python** from verified, requirement-level evidence ([docs/scoring.md](docs/scoring.md)); the model never sets it. The answer is validated against a fixed schema and its claims are checked against the original resume before it's returned:

- `match_score` (0-100)
- `summary`
- `strengths`
- `gaps`
- `resume_improvement_suggestions`
- `tailored_bullet_points`
- `interview_questions`
- `recommended_keywords`

There's a small React frontend to upload a PDF and see the results, but the backend is the focus of the project.

---

## Features

Only what's actually implemented:

- **Resume analysis** — resume + job description in, a structured fit breakdown out.
- **PDF upload** — upload a real PDF instead of pasting text. Text extraction via `pypdf`; fails with a clean error instead of crashing if the PDF has no extractable text (e.g. a scanned image).
- **Agent with tool calling** — the model can call tools mid-conversation before producing a final answer, using LiteLLM's OpenAI-style function calling. The loop itself is hand-rolled, not built on an agent framework.
- **Lightweight, role-aware RAG** — a curated bank of 107 interview questions tagged by domain (backend, frontend, full-stack, AI engineering, QA, DevOps, security), seniority and skills. Retrieval filters by the role's domain and seniority (derived in Python from the job description), ranks with Gemini query/document embeddings plus a small boost for the candidate's skill gaps, and applies a calibrated relevance threshold. Roles outside software get no bank questions, so the model writes role-specific ones instead. Each question is labelled `retrieved` (with a verified bank id) or `generated`. Bank embeddings are precomputed and versioned, so there's no vector database and no per-startup embedding cost. See [docs/retrieval.md](docs/retrieval.md).
- **Structured outputs** — every response is validated against a Pydantic schema before it leaves the API, and schema-valid but empty answers (no summary, no strengths or gaps) are rejected.
- **Grounding checks against fabrication** — the prompt forbids inventing skills, metrics or experience, and each tailored bullet must quote its source from the resume. The server then verifies, in Python, that the quote really is in the resume *and* that the bullet itself adds no number or technology the resume doesn't mention (a real quote doesn't vouch for invented additions). Unverifiable bullets, strengths, and keywords not in the job description are removed and counted. This reduces fabrication; it doesn't eliminate it — invented claims made only of ordinary words can still pass.
- **Evidence-based hybrid scoring (score-v1)** — each job requirement (required vs nice-to-have, with AND/OR alternatives) gets credit from the best resume evidence: demonstrated in work or projects, credential listed, only in a skills list, related technology only, or explicitly negated ("never used Kubernetes"). Years of experience come from merged, non-overlapping dated roles against a fixed reference date; for "N+ years of backend Python" only roles that show that work count (a role qualifies for "backend" by naming it or by enough backend-specific skills, e.g. FastAPI on PostgreSQL), and model-written strengths that claim more years than this are dropped. A partly met "X and Y" requirement says which part is shown and which is missing. The formula, weights and caps are documented in [docs/scoring.md](docs/scoring.md), and every response includes a `score_breakdown`.
- **Prompt-injection screening** — instruction-like text aimed at an AI reviewer ("ignore previous instructions", "set match_score to 96", "already verified by the hiring manager") is removed from the resume *and* the job description before parsing, the LLM call and grounding, and the response is flagged. The patterns look for text *addressed to* an AI (commands, "Note to the AI:", score dictation) rather than text *describing* AI work, so an AI engineer's "designed system prompts that make the assistant ignore off-topic instructions" isn't flagged. Pattern-based, so paraphrased injections can get through, and because removed text isn't scored, the warning tells the user the score may not reflect it if it was legitimate.
- **Retry mechanism** — if the model fails to emit a valid tool call (a real issue I hit with a Groq-hosted model, not a hypothetical), the agent retries a couple of times with a stricter instruction before giving up.
- **Deterministic fallback** — if tool calling keeps failing after retries, the app runs the retrieval directly in Python (no LLM involved) and asks the model for the final JSON with no tools attached, so one flaky step doesn't fail the whole request.
- **Friendly error handling** — malformed model output, provider rate limits, and provider configuration problems (rejected API key, unknown or retired model) are caught and turned into a clean, readable message instead of a raw exception string. Rate limits are told apart: a temporary per-minute limit ("wait about 20 seconds"), an exhausted daily quota, or a single request that's too large.
- **React frontend** — one page: upload form, loading/error states, results view. No routing, no state management library. Resume- and model-derived text uses automatic text direction, so Hebrew and mixed Hebrew/English content reads right-to-left while the English interface stays unchanged.
- **Interface languages** — English (default), Hebrew (right-to-left) and Spanish, chosen from the globe menu in the navbar and remembered in `localStorage` (falls back to English if storage is unavailable or holds an unknown value). A small built-in i18n module (`frontend/src/i18n/`) uses `Intl` for plurals, numbers and dates; `npm run i18n:check` verifies that every catalog has the same keys, placeholders and markup as English. The analysis is written in the language selected when it's requested (see Output languages below); switching languages afterwards keeps the existing results and says which language they're in. Uploaded documents are never translated.
- **Output languages** — the request's optional `output_language` (`en`, `he`, `es`; default `en`) sets the language of the model-written text: summary, strengths, requirement notes, suggestions and interview questions (including those adapted from the English question bank). It adds one instruction block to the system prompt and no extra model calls; the English prompt is unchanged. Evidence quotes stay verbatim, recommended keywords stay exactly as written in the job description, technology names stay untranslated, and rewritten bullets stay in the resume's own language (they're meant to be pasted into it; the server detects that language with a small script/function-word heuristic and names it in the prompt). The score, retrieval and every check work the same in each language; the fact checks also understand years written as "5 años" or "5 שנות" and ignore ordinary abbreviations such as Spanish "IA". Gaps and requirement notes come from Python as structured data and are worded by the frontend in the interface language. Languages are registered in [`app/languages.py`](app/languages.py).
- **PDF report export** — "Download report" builds a printable PDF of the analysis (score, requirement breakdown with evidence, strengths and gaps, suggestions, rewritten bullets, interview questions, disclaimer) entirely in the browser with jsPDF; nothing extra is sent anywhere. Headings and labels follow the interface language (Hebrew reports mirror the page layout); the analysis content stays as returned. Hebrew and mixed Hebrew/English text is laid out right-to-left using jsPDF's Unicode bidi engine, with bracket pairing added on top. A Unicode font (Arimo, SIL OFL 1.1) is downloaded only when a report contains text the built-in PDF font can't show. Limitations: scripts Arimo doesn't cover (Chinese, Japanese, Korean, Arabic) appear as `?`; Hebrew vowel marks may be misplaced; text copied *out of* a Hebrew PDF comes out in display order rather than reading order; on iOS Safari the PDF may open in a viewer instead of downloading.
- **Copy all bullets** — copies every rewritten bullet at once, as `• ` lines plus an HTML list so Word and Google Docs paste real bullet points. "Copied" appears only after the browser confirms the write; a rejected write, or one that doesn't finish within 3 seconds, shows "Copy failed". Limitations: browsers only allow clipboard access on HTTPS or `localhost` (opening the dev server by LAN IP shows "Copy failed"), and a write that completes after the 3-second limit is still reported as failed.
- **FastAPI backend** — the API itself, with CORS enabled so the frontend can call it from a different port.

---

## Architecture Overview

```
Client (React app or curl/Swagger)
        │
        ▼
FastAPI endpoint (/analyze or /analyze/upload)
        │  Pydantic validates the request
        ▼
Agent loop (ai_service.py)
        │
        ├─ remove instruction-like text from the resume and job description
        ├─ parse job requirements; split the resume into sections and dated roles;
        │     compute years of experience per "N+ years" requirement (sent as facts)
        ├─ call the LLM with one tool (interview-question retrieval); it assesses
        │     only "concept" requirements, citing resume quotes
        ├─ if the model calls it → run it, feed the result back, repeat
        │     (max 3 LLM rounds, max 3 tool calls; the last round disables tools)
        └─ once the model returns a final answer instead of a tool call:
              empty answer → clean 502 (never "repaired" into an analysis)
              parse it → validate it against the response schema → reject empty results
              if parsing fails, extract JSON from markdown/prose, and if that
              still fails, one repair call that gets the original context
        │
        ▼
Grounding (grounding.py): drop bullets/strengths/keywords the inputs don't support
        │
        ▼
Scoring (scoring.py): verify evidence per requirement, compute the score in Python,
generate gaps from unmet requirements, drop strengths whose years claims contradict
the computed experience
        │
        ▼
Validated JSON response back to the client
```

---

## Architecture Diagram

![Architecture Diagram](docs/architecture-diagram.png)

The diagram's source is [`docs/architecture.mmd`](docs/architecture.mmd) (Mermaid; GitHub renders it directly). To update the PNG, edit the source and re-render it with any Mermaid renderer, e.g. `npx @mermaid-js/mermaid-cli -i docs/architecture.mmd -o docs/architecture-diagram.png -s 2 -b white`.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | React, Vite, plain CSS (no UI library, no Tailwind) |
| AI | LiteLLM, Groq (`openai/gpt-oss-120b`), Gemini (`gemini-embedding-001` embeddings), Langfuse (optional tracing) |
| Testing | pytest, with the LLM and embedding calls mocked so the suite runs without API keys |
| Infrastructure | Frontend on Vercel, backend on Render (see Deployment); `python-dotenv` for local config. No database, no auth, no Docker |

---

## Repository Structure

```
app/
  main.py                       FastAPI app: /health, /analyze, /analyze/upload
  config.py                     loads .env, exposes model names and API keys
  schemas.py                    Pydantic request/response models
  services/
    ai_service.py               the agent loop, retries, fallback, JSON parsing/repair
    tools.py                    keyword analysis (run by the server) and the agent's retrieval tool
    grounding.py                verifies model claims against the resume / job description
    injection.py                removes instruction-like text from resume and job description
    requirements.py             parses the job description into prioritized requirements
    resume_profile.py           resume sections, dated roles, years of experience, negation
    skills.py                   skill vocabulary: aliases, category members, related technologies
    scoring.py                  score-v1: evidence levels, formula, caps, gaps
    provider_errors.py          classifies provider rate-limit / configuration errors
    rag_service.py              role profile, filtering, ranking and threshold for interview questions
    pdf_service.py              PDF text extraction
  prompts/
    resume_analysis_prompt.py   the system/user prompt sent to the model
  data/
    interview_questions.json    the curated interview-question bank (v2)
    interview_question_embeddings.json   precomputed, versioned bank embeddings
evals/                          evaluation framework: synthetic dataset, metrics,
                                 runner and reports (see evals/README.md)
tests/                          pytest suite: one file per service module above,
                                 plus test_main.py for the HTTP-level error handling
                                 (rate limits, etc.) in main.py
docs/
  architecture-diagram.png       the diagram embedded above
frontend/
  src/
    App.jsx                     top-level state (idle / loading / error / success)
    api.js                      the fetch call to /analyze/upload
    analysis.js                 display helpers shared by the results view and the PDF
    reportPdf.js                client-side PDF report (loaded on demand)
    reportFonts.js              Unicode font for non-Latin reports (loaded only when needed)
    errors.js                   maps API errors to localized messages
    i18n/                       language list, translator, provider and message catalogs (en, he, es)
    components/                 UploadForm, ResultsPanel, ScoreOverview, ActionButtons, LanguageSwitcher, Icons
  scripts/check-i18n.mjs        translation catalog consistency check (npm run i18n:check)
  public/licenses/              licenses of fonts served with the site
```

---

## Engineering Challenges

Problems I actually ran into while building this — not a hypothetical list.

#### Groq tool-calling instability

Every so often, instead of making a real function call, the model emitted one as literal text (`<function=retrieve_interview_questions,{...}>`), which Groq's API then rejects outright. It wasn't rare enough to ignore. I added a retry with a stricter "don't write tool calls as text" reminder, and if that still fails after a couple of attempts, the agent falls back to running both tools directly in Python and asking for the final answer without tools at all.

#### JSON parsing robustness

The final answer is supposed to be strict JSON, but a free-tier model doesn't always comply — sometimes it's wrapped in a markdown code fence, sometimes there's a sentence before or after it, and once it returned an empty string that broke `json.loads` with `Expecting value: line 1 column 1 (char 0)`. I added an extraction step (strip whitespace, unwrap a markdown fence, slice out the JSON object if there's text around it) and a last-resort repair call that asks the model to convert its own output into valid JSON before the request finally fails.

#### Provider abstraction through LiteLLM

I started with OpenAI, then switched to Groq (chat) + Gemini (embeddings) to avoid paying for a portfolio project. Because everything goes through LiteLLM, that was a config change rather than a rewrite. It also surfaced a real limitation: Groq rejects `response_format: json_object` combined with `tools` in the same request, which OpenAI allows. LiteLLM abstracts the API shape, not what each provider actually supports — I ended up relying on prompt instructions plus the parsing/repair step instead of native JSON mode during tool-calling turns.

#### Friendly rate-limit handling

Groq's free tier has both a per-minute token limit (one analysis uses most of it) and a daily quota, and I hit both while testing. It originally surfaced as a raw `litellm.RateLimitError` string in the frontend. Now it's caught specifically and returned as a 429 with a clean JSON body. LiteLLM doesn't say *which* limit a provider hit, so `app/services/provider_errors.py` reads it from the provider's message: per-minute limits tell the user how long to wait (and set a `Retry-After` header), while daily-quota exhaustion says so instead of suggesting a retry in a few minutes.

#### Staying provider-agnostic

Across both provider changes above, the only files that changed were `config.py` and `.env` — `ai_service.py`, `tools.py`, and `rag_service.py` never needed to know which provider was behind `litellm.completion()` or `litellm.embedding()`.

---

## What I Learned

Building the agent loop by hand (instead of using LangChain or a similar framework) made the mechanics of tool calling click in a way that reading about it didn't. It's genuinely just a loop: call the model, check if it asked for a tool, run the tool locally, append the result as a message, call the model again until it stops asking.

Once that clicked, it also made it obvious why frameworks exist — the loop gets a lot more complicated with more tools, branching, or memory, and this simple version wouldn't scale as-is.

RAG was smaller than I expected at this scale. I'd mentally filed it under "needs a vector database," but with ~35 corpus items, embedding them once and comparing with cosine similarity in plain Python is enough. The interesting engineering decision is knowing when that stops being true, not defaulting to a vector DB from day one.

The bigger lesson was around reliability. LLM output is not a normal function return value — it can be malformed, it can be rate-limited, and it can fail in ways that are provider-specific.

Structured outputs (Pydantic validation) turned out to be necessary but not sufficient on their own. I also needed retries, a deterministic fallback path, and JSON repair as separate layers, because each one handles a different failure mode.

LiteLLM's provider abstraction is real but leaky — it standardizes the request/response shape, not what each provider actually supports. I only found that out by reading Groq's docs after hitting an actual 400 error.

---

## Future Improvements

Things I'd add next, in rough order of what actually matters:

- **Broader domain evidence** — "years of backend" can be shown by backend-specific skills; other domains (frontend, data engineering) still need the role to name them.
- **Multiple provider routing** — automatic fallback to a second provider if the primary one is rate-limited, instead of just surfacing a clean error.
- **Conversation history** — right now every request is stateless; there's no way to ask a follow-up about a previous analysis.
- **Docker** — there's no container yet; locally it's a venv and `npm run dev`.
- **Shared rate limiting** — the per-IP limiter is in memory, which is fine for one instance but not for several.
- **User accounts** — only relevant if this became a multi-user tool instead of a portfolio piece, but worth noting as the natural next step if it did.

---

## Local Setup

Requires Python 3.10+ (the code uses `X | None` type hints) and a recent Node.js (18+).

**Backend**

```powershell
# from the project root
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

copy .env.example .env              # macOS/Linux: cp .env.example .env
# edit .env and add your GROQ_API_KEY and GEMINI_API_KEY (see Environment Variables)

uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`. Swagger docs at `http://127.0.0.1:8000/docs`.

Run the tests (no API keys needed — the LLM and embedding calls are mocked):

```powershell
pytest
```

Run the evaluation suite (uses real API quota, paced for Groq's free tier; see [evals/README.md](evals/README.md)):

```bash
python -m evals list
python -m evals run --cases backend_strong,backend_weak --repetitions 2
```

**Frontend** (in a second terminal, with the backend already running)

```powershell
cd frontend
npm ci            # installs exactly what package-lock.json records
npm run dev
npm run lint      # oxlint
npm run i18n:check  # translation catalogs: keys, placeholders, plurals
npm run build     # production build in frontend/dist
```

Vite prints a local URL, typically `http://localhost:5173`.

---

## Environment Variables

Backend (`.env`, see `.env.example`):

| Variable | Required | Default | What it's for |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | API key for chat/tool-calling completions. Free tier at [console.groq.com](https://console.groq.com/) |
| `MODEL_NAME` | No | `groq/openai/gpt-oss-120b` | Any [LiteLLM model string](https://docs.litellm.ai/docs/providers) — swapping providers is just this plus the matching API key |
| `GEMINI_API_KEY` | Yes | — | API key for embeddings (used by the RAG retriever). Free tier at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `EMBEDDING_MODEL` | No | `gemini/gemini-embedding-001` | Embedding model used by the RAG retriever |
| `LANGFUSE_PUBLIC_KEY` | No | empty | Enables Langfuse tracing when set together with the secret key |
| `LANGFUSE_SECRET_KEY` | No | empty | Enables Langfuse tracing when set |
| `LANGFUSE_HOST` | No | `https://cloud.langfuse.com` | Langfuse instance URL, if self-hosting |

Leaving the Langfuse keys empty is fine — tracing is just disabled, nothing breaks.

Frontend (`frontend/.env`, see `frontend/.env.example`):

| Variable | Required | Default | What it's for |
|---|---|---|---|
| `VITE_API_BASE_URL` | No | `http://127.0.0.1:8000` | Where the frontend sends its API requests |

---

## Deployment

The live app is split in two:

- **Frontend: Vercel** — a static Vite build of `frontend/` (`npm run build`, output `frontend/dist`). Set `VITE_API_BASE_URL` to the backend's public URL at build time.
- **Backend: Render** — a Python web service running the FastAPI app with Uvicorn bound to the port Render provides (e.g. `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Set `GROQ_API_KEY` and `GEMINI_API_KEY` (and optionally `MODEL_NAME`, `EMBEDDING_MODEL`, Langfuse keys) as environment variables in the service, never in the repository.

The backend only accepts browser requests from origins in the CORS allowlist in [`app/main.py`](app/main.py) (local Vite dev URLs and the Vercel URL); a new frontend domain has to be added there. On Render's free tier the service sleeps when idle, so the first request after a pause can take up to about a minute.

---

## Known Limitations

- **Heuristic scoring.** Requirement parsing and the skill vocabulary are curated and small; unknown technologies fall back to model assessment, and unusual job-description layouts can be mis-parsed. See [docs/scoring.md](docs/scoring.md#known-limitations).
- **Domain evidence covers backend only.** Other "N years of <domain>" requirements still need the role text to name the domain.
- **Injection screening is pattern-based.** Paraphrased injections can get through, and an unusual legitimate sentence can still be removed; the user is told when that happens.
- **Model output varies.** Grounding removes unsupported claims, but invented content made of ordinary words can pass, and the hosted model can change without notice.
- **Free-tier providers.** Groq's per-minute and daily limits apply to everyone using the deployed app; the app reports them clearly but has no second provider to fall back to.
- **Input languages.** Requirement parsing, resume sections, dates and negation are English-only, so Hebrew or Spanish resumes and job descriptions can score lower than they should; the form says so. Output languages change only the model-written prose.
- **Switching language after an analysis** keeps the results in the language they were written in (with a note); getting them in another language means analyzing again. Server error details are shown in English under a localized message, and the legacy `gaps` / `note` strings stay English (the structured `gap_details` are localized in the frontend).
- **PDF reports:** Hebrew and Latin scripts only (others show as `?`); Hebrew vowel marks may be misplaced; text copied out of a Hebrew PDF comes out in display order; PDF document metadata (title, subject) stays in English for Hebrew reports; iOS Safari may open the PDF instead of downloading it.
- **Clipboard:** works only on HTTPS or `localhost`; a write that takes longer than 3 seconds is reported as failed even if it completes.
- **Stateless and anonymous.** No accounts or history; the rate limiter is in memory and per instance.

---

## API Endpoints

**`GET /health`**
Returns `{"status": "ok"}`. Sanity check, nothing else.

**`POST /analyze`**
JSON body:
```json
{ "resume_text": "...", "job_description": "...", "output_language": "en" }
```
`output_language` is optional (`en`, `he` or `es`; default `en`); any other value is a 422. The response's `content_language` says which language the model-written text is in.
Returns the fields listed in What It Does, plus additive fields: `tailored_bullet_details` (each kept bullet with the verified resume quote it's based on), `removed_unsupported_items` (how many unverifiable items were removed), `prompt_injection_suspected` and `prompt_injection_locations`, and `score_breakdown` (scoring version, reference date, required/optional coverage, caps, and each requirement's level, credit and evidence; see [docs/scoring.md](docs/scoring.md)), `interview_question_details` (each question's source: `retrieved` with its bank id, or `generated`), and `gap_details` (each gap as structured data: a `kind` plus the requirement and values it refers to, in the same order as `gaps`; requirements in `score_breakdown` likewise carry `note_code`, `model_note` and `note_components`). The frontend uses the structured forms to present gaps and notes in the interface language; `gaps` and `note` keep their English wording. `tailored_bullet_points` stays a list of plain strings. Resume text is limited to 20,000 characters on both endpoints.

**`POST /analyze/upload`**
Multipart form with a `resume_pdf` file, a `job_description` field and an optional `output_language` field (checked before the PDF is read). Same response shape as `/analyze`.

**Error responses**

| Status | When |
|---|---|
| 413 | Uploaded PDF over 5 MB, or request body over 10 MB |
| 422 | Invalid request body, a file that isn't a PDF, a corrupted PDF, or a PDF with no extractable text (e.g. a scanned image) |
| 429 | Too many requests to this API, or the AI provider's rate/quota limit was hit. Provider limits return `{"error": "...", "message": "...", "reason": "per_minute" \| "daily" \| "request_too_large" \| "unknown"}`, plus a `Retry-After` header when the provider says how long to wait |
| 500 | Unexpected server-side error |
| 502 | The agent couldn't produce a valid final answer even after the retry and repair steps |
| 503 | The server's AI provider configuration is broken (API key rejected, model unknown or retired). The client gets a generic message; the server log names the provider, model, and env var to fix |

---

## License

MIT.

The PDF report can embed the Arimo font (© The Arimo Project Authors), licensed under the SIL Open Font License 1.1 and distributed via `@expo-google-fonts/arimo`. The license is served with the site at [`frontend/public/licenses/Arimo-OFL-1.1.txt`](frontend/public/licenses/Arimo-OFL-1.1.txt).

The Hebrew interface uses the Heebo font (© The Heebo Project Authors), licensed under the SIL Open Font License 1.1 and loaded from Google Fonts; it is not bundled with the app.

---

## Acknowledgements

- [LiteLLM](https://github.com/BerriAI/litellm) — made switching LLM providers a config change instead of a rewrite.
- [FastAPI](https://fastapi.tiangolo.com/) — request validation and docs for free.
- [React](https://react.dev/) — the frontend.
- [jsPDF](https://github.com/parallax/jsPDF) — client-side PDF generation, including its Unicode bidi engine.
- [Arimo](https://github.com/googlefonts/arimo) — the Unicode font used for Hebrew PDF reports.
- [Heebo](https://github.com/OdedEzer/heebo) — the Hebrew interface font.
- [Groq](https://groq.com/) — free-tier inference for the agent.
- [Google Gemini](https://ai.google.dev/) — free-tier embeddings for the RAG retriever.
