import { it, expect, vi } from "vitest"
import { render, screen, act } from "@testing-library/react"
import { ResponseState } from "./response-state"

it.each([
  ["policy_refusal", "Declined by safety policy"],
  ["insufficient_evidence", "Insufficient evidence"],
] as const)("announces delivered %s separately from failures", (outcome, title) => {
  render(
    <ResponseState
      turn={{
        question: "q",
        answer: "a",
        state: { kind: "done", receipt: { outcome, sources: [], message_id: "m" } },
      }}
    />,
  )
  expect(screen.getByRole("status")).toHaveTextContent(title)
  expect(screen.queryByRole("alert")).toBeNull()
})
it.each([
  ["rate_limited", "Rate limit reached"],
  ["guard_unavailable", "Safety service unavailable"],
  ["guard_blocked", "Declined by safety policy"],
  ["quota_exhausted", "Provider quota exhausted"],
  ["internal", "Generation failed"],
  ["cancelled", "Generation stopped"],
  ["network", "Connection interrupted"],
  ["protocol", "Invalid response"],
] as const)("identifies %s and marks partial output incomplete", (code, title) => {
  render(
    <ResponseState
      turn={{ question: "q", answer: "partial", state: { kind: "incomplete", code, reason: "" } }}
    />,
  )
  expect(screen.getByRole("alert")).toHaveTextContent(title)
  expect(screen.getByRole("alert")).toHaveTextContent("Incomplete response")
})
it("resets the stall timer whenever more text arrives", () => {
  vi.useFakeTimers()
  try {
    const stream = (answer: string) => (
      <ResponseState
        turn={{ question: "q", answer, state: { kind: "streaming", stage: "generating" } }}
      />
    )
    const { rerender } = render(stream("one"))
    act(() => {
      vi.advanceTimersByTime(9000)
    })
    rerender(stream("one two"))
    act(() => {
      vi.advanceTimersByTime(9000)
    })
    expect(screen.getByRole("status")).toHaveTextContent("Receiving answer")
    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(screen.getByRole("status")).toHaveTextContent("Still waiting for more text")
    rerender(stream("one two three"))
    expect(screen.getByRole("status")).toHaveTextContent("Receiving answer")
  } finally {
    vi.useRealTimers()
  }
})
it("announces slow progress without asserting completion", () => {
  vi.useFakeTimers()
  try {
    render(
      <ResponseState
        turn={{ question: "q", answer: "", state: { kind: "streaming", stage: "guard" } }}
      />,
    )
    expect(screen.getByRole("status")).toHaveTextContent("Checking safety")
    act(() => {
      vi.advanceTimersByTime(12000)
    })
    expect(screen.getByRole("status")).toHaveTextContent("Still waiting")
  } finally {
    vi.useRealTimers()
  }
})
