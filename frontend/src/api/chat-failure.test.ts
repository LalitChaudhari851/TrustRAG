import { it, expect } from "vitest"
import { classify, StreamError, retryDeadline, httpFailure } from "./chat-failure"

it("accepts delta seconds and HTTP dates, ignoring stale and malformed delays", () => {
  const now = Date.UTC(2026, 0, 1)
  expect(retryDeadline("10", now)).toBe(now + 10000)
  expect(retryDeadline(new Date(now + 4000).toUTCString(), now)).toBe(now + 4000)
  for (const value of [
    null,
    "",
    "-1",
    "2028-04-21",
    "3.5",
    "invalid",
    "0",
    new Date(now - 1000).toUTCString(),
  ])
    expect(retryDeadline(value, now)).toBe(0)
})
it.each([
  [429, "rate_limited", true],
  [422, "invalid_request", true],
  [500, "internal", false],
  [502, "unavailable", false],
  [503, "unavailable", false],
  [504, "timeout", false],
] as const)("classifies HTTP %i without using the server body", (status, code, rejected) => {
  const error = httpFailure(new Response("secret", { status, headers: { "Retry-After": "60" } }))
  expect(error).toMatchObject({ code, rejected })
  expect(error.retryAt).toBeGreaterThan(Date.now())
  expect(error.message).not.toContain("secret")
})
it("distinguishes user cancellation, timeout and connection loss", () => {
  expect(classify(new Error(), true)).toBe("cancelled")
  expect(classify(new DOMException("", "TimeoutError"), false)).toBe("timeout")
  expect(classify(new TypeError("network"), false)).toBe("network")
  expect(classify(new StreamError("guard_unavailable"), false)).toBe("guard_unavailable")
})
