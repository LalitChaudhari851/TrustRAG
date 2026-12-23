import { useLayoutEffect, useRef, useState } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { restoreTurns } from "./history"
import type { AnswerReceipt } from "./citations"
import { ThreadUnavailable } from "@/api/access"
import { StreamError, classify, type FailureCode } from "@/api/chat-failure"
import { type Stage } from "@/api/stream"
import { chatRequest, type Thread } from "@/api/contracts"
import { useAuth } from "@/features/auth/context"

export type Turn = {
  question: string
  answer: string
  state:
    | { kind: "streaming"; stage: Stage | "sending" }
    | { kind: "done"; receipt: AnswerReceipt }
    | { kind: "incomplete"; reason: string; code?: FailureCode; rejected?: boolean }
}
export function useChat(
  onCreated: (id: string) => void,
  initial: Thread | undefined,
  onUnavailable: () => void,
  onWait: (until: number) => void,
) {
  const { connection } = useAuth()
  const client = useQueryClient()
  const [turns, setTurns] = useState<Turn[]>(() => restoreTurns(initial?.messages ?? []))
  const [needsSync, setNeedsSync] = useState(
    () => initial?.messages.some((m) => m.turn_status === "pending") ?? false,
  )
  const [checking, setChecking] = useState(false)
  const [syncError, setSyncError] = useState("")
  const [revision, setRevision] = useState(0)
  const request = useRef<AbortController | null>(null)
  const thread = useRef(initial?.id)
  const [canRefresh, setCanRefresh] = useState(!!initial?.id)
  useLayoutEffect(
    () => () => {
      request.current?.abort()
      request.current = null
    },
    [],
  )
  async function send(question: string) {
    if (!connection || request.current || needsSync) return
    const payload = chatRequest.parse(
      thread.current ? { q: question, thread_id: thread.current } : { q: question },
    )
    const controller = new AbortController()
    request.current = controller
    let answer = ""
    let frame = 0
    let stage: Stage | "sending" = "sending"
    const snapshot = (state: Turn["state"]): Turn => ({ question: payload.q, answer, state })
    const initial = snapshot({ kind: "streaming", stage })
    setSyncError("")
    setTurns((previous) => {
      const last = previous.at(-1)
      const retry =
        last?.state.kind === "incomplete" && last.state.rejected && last.question === payload.q
      return [...(retry ? previous.slice(0, -1) : previous), initial]
    })
    const replace = (state: Turn["state"]) => {
      if (request.current !== controller) return
      const next = snapshot(state)
      setTurns((previous) => [...previous.slice(0, -1), next])
    }
    const render = () => {
      if (!frame)
        frame = requestAnimationFrame(() => {
          frame = 0
          replace({ kind: "streaming", stage })
        })
    }
    try {
      const receipt = await connection.stream(payload, controller.signal, {
        thread(id) {
          thread.current = id
          setCanRefresh(true)
          onCreated(id)
          void client.invalidateQueries({ queryKey: ["threads", connection.generation] })
        },
        stage(value) {
          stage = value
          render()
        },
        delta(text) {
          answer += text
          render()
        },
      })
      controller.signal.throwIfAborted()
      replace({ kind: "done", receipt })
    } catch (error) {
      if (request.current !== controller) return
      if (error instanceof ThreadUnavailable) {
        onUnavailable()
        return
      }
      const code = classify(error, controller.signal.aborted)
      const rejected = error instanceof StreamError && error.rejected
      if (error instanceof StreamError && error.retryAt) onWait(error.retryAt)
      setNeedsSync(!rejected)
      replace({ kind: "incomplete", reason: "", code, rejected })
    } finally {
      cancelAnimationFrame(frame)
      if (request.current === controller) {
        request.current = null
        void client.invalidateQueries({ queryKey: ["threads", connection.generation] })
      }
    }
  }
  // A cancelled POST can still commit. Recovery is strictly read-only.
  async function refresh() {
    if (!connection || request.current || !thread.current) return false
    const controller = new AbortController()
    request.current = controller
    setChecking(true)
    setSyncError("")
    try {
      const detail = await connection.history(thread.current, controller.signal)
      if (request.current !== controller) return false
      const pending = detail.messages.some((message) => message.turn_status === "pending")
      setNeedsSync(pending)
      if (pending) {
        setSyncError("The server still has a pending turn. Check again later.")
        return false
      }
      setTurns(restoreTurns(detail.messages))
      setRevision((value) => value + 1)
      void client.invalidateQueries({ queryKey: ["threads", connection.generation] })
      return true
    } catch (error) {
      if (request.current !== controller) return false
      if (error instanceof ThreadUnavailable) onUnavailable()
      else setSyncError("Could not check saved messages. Reconnect and try again.")
      return false
    } finally {
      if (request.current === controller) {
        request.current = null
        setChecking(false)
      }
    }
  }
  return {
    turns,
    send,
    stop: () => request.current?.abort(),
    busy: turns.at(-1)?.state.kind === "streaming",
    needsSync,
    canRefresh,
    checking,
    syncError,
    refresh,
    revision,
  }
}
