const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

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
  return "Something went wrong while analyzing the resume.";
}

export async function analyzeResumeUpload(file, jobDescription) {
  const formData = new FormData();
  formData.append("resume_pdf", file);
  formData.append("job_description", jobDescription);

  let response;
  try {
    response = await fetch(`${API_BASE_URL}/analyze/upload`, {
      method: "POST",
      body: formData,
    });
  } catch {
    throw new Error(
      `Could not reach the API at ${API_BASE_URL}. Is the backend running?`
    );
  }

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(extractErrorMessage(body));
  }

  return body;
}
