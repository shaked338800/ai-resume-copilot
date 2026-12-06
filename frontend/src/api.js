export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// A failed analysis request. `serverMessage` is the API's own (English) text,
// when there is one; `status` and `reason` are the structured parts that the
// interface uses to describe the error in the selected language.
export class ApiError extends Error {
  constructor({ kind, status = null, reason = null, serverMessage = "" }) {
    super(serverMessage || kind);
    this.name = "ApiError";
    this.kind = kind; // "network" | "http"
    this.status = status;
    this.reason = reason;
    this.serverMessage = serverMessage;
  }
}

function extractErrorMessage(body) {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  // Some error responses (e.g. provider rate limits) use a clean
  // {"error": "...", "message": "..."} shape instead of FastAPI's default
  // {"detail": ...} wrapper - prefer the friendlier "message" field.
  if (typeof body?.message === "string") return body.message;
  if (typeof body?.error === "string") return body.error;
  return "";
}

// outputLanguage: the language the analysis text is written in (en, he, es).
// The API treats a missing value as English.
export async function analyzeResumeUpload(file, jobDescription, outputLanguage) {
  const formData = new FormData();
  formData.append("resume_pdf", file);
  formData.append("job_description", jobDescription);
  if (outputLanguage) formData.append("output_language", outputLanguage);

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/analyze/upload`, {
      method: "POST",
      body: formData,
    });
  } catch {
    throw new ApiError({ kind: "network" });
  }

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    throw new ApiError({
      kind: "http",
      status: response.status,
      reason: typeof body?.reason === "string" ? body.reason : null,
      serverMessage: extractErrorMessage(body),
    });
  }

  return body;
}
