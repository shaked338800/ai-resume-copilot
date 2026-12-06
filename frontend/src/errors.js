import { API_BASE_URL } from "./api";

const RATE_LIMIT_KEYS = {
  per_minute: "apiErrors.rateLimitPerMinute",
  daily: "apiErrors.rateLimitDaily",
  request_too_large: "apiErrors.rateLimitTooLarge",
};

// How to describe a failed analysis: { message, detail }.
//
// In English the API's own message is shown exactly as before. In other
// languages the message is chosen from the HTTP status and the structured
// `reason` field - never by reading the English text. Where that can only be
// described generally (422, 502, unexpected statuses), the server's original
// message is kept as `detail`, so no information is lost.
export function describeError(error, t, lang) {
  if (error?.kind === "network") return { message: t("apiErrors.network", { url: API_BASE_URL }), detail: "" };

  const serverMessage = error?.serverMessage || "";
  if (lang === "en") return { message: serverMessage || t("apiErrors.generic"), detail: "" };

  const { status, reason } = error ?? {};
  if (status === 413) return { message: t("apiErrors.tooLarge"), detail: "" };
  if (status === 429) return { message: t(RATE_LIMIT_KEYS[reason] ?? "apiErrors.rateLimit"), detail: "" };
  if (status === 503) return { message: t("apiErrors.unavailable"), detail: "" };
  if (status === 500) return { message: t("apiErrors.server"), detail: "" };
  const key = status === 422 ? "apiErrors.invalidInput" : status === 502 ? "apiErrors.badResponse" : "apiErrors.generic";
  return { message: t(key), detail: serverMessage };
}
