export const failureCodes = [
  "guard_blocked",
  "guard_unavailable",
  "rate_limited",
  "quota_exhausted",
  "no_context",
  "internal",
] as const
export type FailureCode =
  | (typeof failureCodes)[number]
  | "network"
  | "timeout"
  | "protocol"
  | "cancelled"
  | "unavailable"
  | "invalid_request"

export const descriptions: Record<FailureCode, string> = {
  guard_blocked: "This request was declined by the safety policy.",
  guard_unavailable: "Safety checks are unavailable. Try again later.",
  rate_limited: "Wait before sending another message.",
  quota_exhausted:
    "The model provider’s usage quota has been reached. Contact your workspace administrator.",
  no_context: "Try naming a document, section or exact term.",
  internal: "TrustRAG could not finish generating an answer. The cause is unknown.",
  network: "Check your connection. The server may have saved a reply.",
  timeout: "The request timed out. The server may still finish this turn.",
  protocol: "The response could not be verified.",
  cancelled: "The server may still save a reply.",
  unavailable: "The service could not deliver an answer. Check again later.",
  invalid_request: "Review your question and its length before sending.",
}

export class StreamError extends Error {
  constructor(
    readonly code: FailureCode,
    message = descriptions[code],
    readonly retryAt = 0,
    readonly rejected = false,
  ) {
    super(message)
  }
}

export function retryDeadline(value: string | null, now = Date.now()) {
  if (!value?.trim()) return 0
  const raw = value.trim()
  const deadline = /^\d+$/.test(raw)
    ? now + Number(raw) * 1000
    : /^[A-Za-z]{3,9},/.test(raw)
      ? Date.parse(raw)
      : NaN
  return Number.isSafeInteger(deadline) && deadline > now ? deadline : 0
}

export function httpFailure(response: Response) {
  const retryAt = retryDeadline(response.headers.get("retry-after"))
  switch (response.status) {
    case 429:
      return new StreamError("rate_limited", undefined, retryAt, true)
    case 422:
      return new StreamError("invalid_request", undefined, retryAt, true)
    case 408:
    case 504:
      return new StreamError("timeout", undefined, retryAt)
    case 502:
    case 503:
      return new StreamError("unavailable", undefined, retryAt)
    default:
      return new StreamError("internal", undefined, retryAt)
  }
}

export function classify(error: unknown, cancelled: boolean): FailureCode {
  if (cancelled) return "cancelled"
  if (error instanceof StreamError) return error.code
  if (
    typeof error === "object" &&
    error !== null &&
    "name" in error &&
    error.name === "TimeoutError"
  )
    return "timeout"
  return "network"
}
