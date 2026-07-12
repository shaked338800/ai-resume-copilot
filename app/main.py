"""FastAPI app entrypoint: exposes /health, /analyze, and /analyze/upload."""
import litellm
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.schemas import ResumeAnalysisRequest, ResumeAnalysisResponse
from app.services.ai_service import analyze_resume
from app.services.pdf_service import extract_text_from_pdf

app = FastAPI(title="AI Resume Copilot", version="0.1.0")

# Allows the local Vite dev server (a different origin/port) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://ai-resume-copilot-six.vercel.app",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# litellm.RateLimitError covers any provider's rate/quota limit (Groq's included),
# so this stays correct even if MODEL_NAME later points at a different provider.
RATE_LIMIT_RESPONSE_BODY = {
    "error": "Daily AI quota reached.",
    "message": (
        "The free AI provider has reached its daily usage limit. "
        "Please try again in a few minutes."
    ),
}


def _rate_limit_response() -> JSONResponse:
    return JSONResponse(status_code=429, content=RATE_LIMIT_RESPONSE_BODY)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/analyze", response_model=ResumeAnalysisResponse)
def analyze(request: ResumeAnalysisRequest) -> ResumeAnalysisResponse:
    try:
        return analyze_resume(request.resume_text, request.job_description)
    except litellm.RateLimitError:
        return _rate_limit_response()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {exc}") from exc


@app.post("/analyze/upload", response_model=ResumeAnalysisResponse)
def analyze_upload(
    resume_pdf: UploadFile = File(...),
    job_description: str = Form(...),
) -> ResumeAnalysisResponse:
    try:
        resume_text = extract_text_from_pdf(resume_pdf.file.read())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        return analyze_resume(resume_text, job_description)
    except litellm.RateLimitError:
        return _rate_limit_response()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {exc}") from exc
