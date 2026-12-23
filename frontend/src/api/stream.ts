import { StreamError, failureCodes } from "./chat-failure"
import { createParser } from "eventsource-parser"
import { z } from "zod"
import { sourceItem } from "./contracts"

const stage = z.enum(["guard", "retrieval", "generating"])
const token = z.object({ delta: z.string() })
const sources = z.array(sourceItem)
// Only ordinary, typed completion fields. Malformed optional diagnostics never
// make an otherwise valid answer fail or enable access to a trace.
const duration = z.number().int().nonnegative().nullish().catch(undefined)
const terminal = z.object({
  message_id: z.string().trim().min(1),
  retrieval_mode: z.enum(["tinybert", "rrf", "fusion"]).optional().catch(undefined),
  latency_ms: duration,
  time_to_first_token_ms: duration,
  cited_source_ids: z.array(z.string()).optional(),
  invalid_citation_numbers: z.array(z.number().int().nonnegative()).optional(),
  outcome: z.enum(["generated", "conversation", "policy_refusal", "insufficient_evidence"]),
})
const failure = z.object({
  code: z.enum(failureCodes),
  retryable: z.boolean(),
  message: z.string(),
})
export type Completion = z.infer<typeof terminal> & { sources: z.infer<typeof sources> }
export type Stage = z.infer<typeof stage>
export type Observer = {
  thread: (id: string) => void
  stage: (value: Stage) => void
  delta: (text: string) => void
}

export async function consume(
  response: Response,
  signal: AbortSignal,
  observer: Observer,
): Promise<Completion> {
  if (
    !response.body ||
    response.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase() !==
      "text/event-stream"
  ) {
    await response.body?.cancel()
    throw new StreamError("protocol", "Expected a stream from TrustRAG.")
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder("utf-8", { fatal: true })
  let completion: Completion | undefined
  let hasText = false
  let cards: z.infer<typeof sources> | undefined
  const parser = createParser({
    maxBufferSize: 1024 * 1024,
    onError() {
      throw new StreamError("protocol", "Malformed event stream.")
    },
    onEvent({ event, data }) {
      if (completion) return
      signal.throwIfAborted()
      if (event === "trace") return
      const payload: unknown = JSON.parse(data)
      switch (event) {
        case "status":
          observer.stage(z.object({ stage }).parse(payload).stage)
          break
        case "sources":
          if (cards) throw new StreamError("protocol", "Duplicate source list.")
          cards = sources.parse(payload)
          break
        case "token": {
          const { delta } = token.parse(payload)
          if (delta.trim()) hasText = true
          observer.delta(delta)
          break
        }
        case "error":
          throw new StreamError(failure.parse(payload).code)
        case "done":
          if (!hasText) throw new StreamError("protocol", "No answer text was received.")
          completion = { ...terminal.parse(payload), sources: cards ?? [] }
          break
        default:
          throw new StreamError("protocol", "Unexpected stream event.")
      }
    },
  })
  const cancel = () => {
    void reader.cancel().catch(() => {})
  }
  signal.addEventListener("abort", cancel, { once: true })
  try {
    while (!completion) {
      signal.throwIfAborted()
      const { value, done } = await reader.read()
      signal.throwIfAborted()
      // Do not flush an unterminated frame at EOF.
      if (done) throw new StreamError("network", "Connection closed before the answer finished.")
      try {
        parser.feed(decoder.decode(value, { stream: true }))
      } catch (error) {
        signal.throwIfAborted()
        if (error instanceof StreamError) throw error
        throw new StreamError("protocol")
      }
    }
    return completion
  } finally {
    signal.removeEventListener("abort", cancel)
    cancel()
    reader.releaseLock()
  }
}
