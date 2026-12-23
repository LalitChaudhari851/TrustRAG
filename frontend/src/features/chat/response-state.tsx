import { useEffect, useState } from "react"
import {
  CircleAlert,
  CircleStop,
  CloudOff,
  Hourglass,
  LoaderCircle,
  SearchX,
  ShieldAlert,
  ShieldCheck,
  WifiOff,
  type LucideIcon,
} from "lucide-react"
import { descriptions, type FailureCode } from "@/api/chat-failure"
import type { Turn } from "./use-chat"

const notices: Record<FailureCode, [string, LucideIcon]> = {
  guard_blocked: ["Declined by safety policy", ShieldCheck],
  guard_unavailable: ["Safety service unavailable", ShieldAlert],
  rate_limited: ["Rate limit reached", Hourglass],
  quota_exhausted: ["Provider quota exhausted", CloudOff],
  no_context: ["Insufficient evidence", SearchX],
  internal: ["Generation failed", CircleAlert],
  unavailable: ["Answer service unavailable", CloudOff],
  timeout: ["Response timed out", Hourglass],
  protocol: ["Invalid response", CircleAlert],
  network: ["Connection interrupted", WifiOff],
  cancelled: ["Generation stopped", CircleStop],
  invalid_request: ["Question rejected", CircleAlert],
}
const stages = {
  sending: "Sending question",
  guard: "Checking safety",
  retrieval: "Searching documents",
  generating: "Writing answer",
}

function Progress({ label, length }: { label: string; length: number }) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    setSlow(false)
    const timer = setTimeout(() => setSlow(true), 12000)
    return () => clearTimeout(timer)
  }, [label, length])
  return (
    <div role="status" className="phase" aria-atomic="true">
      <LoaderCircle className="animate-spin" size={16} aria-hidden />
      {slow
        ? "Still waiting for " +
          (length ? "more text" : "a response") +
          ". You can stop at any time."
        : label + "…"}
    </div>
  )
}

export function ResponseState({ turn }: { turn: Turn }) {
  const { state, answer } = turn
  if (state.kind === "streaming")
    return (
      <Progress length={answer.length} label={answer ? "Receiving answer" : stages[state.stage]} />
    )
  const outcome = state.kind === "done" ? state.receipt.outcome : undefined
  if (
    state.kind === "done" &&
    outcome !== "insufficient_evidence" &&
    outcome !== "policy_refusal"
  ) {
    return outcome ? (
      <span role="status" className="sr-only">
        Response complete
      </span>
    ) : null
  }
  if (state.kind === "incomplete" && !state.code)
    return <p className="saved-status">{state.reason}</p>
  const code =
    state.kind === "incomplete"
      ? state.code!
      : outcome === "policy_refusal"
        ? "guard_blocked"
        : "no_context"
  const [title, Icon] = notices[code]
  const complete = state.kind === "done"
  const detail =
    complete && code === "guard_blocked"
      ? "Ask a different question that follows your workspace policy."
      : code === "guard_unavailable"
        ? "TrustRAG needs to complete safety checks before it can answer."
        : descriptions[code]
  return (
    <div
      className="turn-notice"
      data-tone={complete || code === "cancelled" ? "neutral" : "warning"}
      role={complete ? "status" : "alert"}
      aria-atomic="true"
    >
      <Icon size={18} aria-hidden />
      <div>
        <strong>{title}</strong>
        <p>
          {!complete && <span className={answer ? "" : "sr-only"}>Incomplete response. </span>}
          {detail}
        </p>
      </div>
    </div>
  )
}
