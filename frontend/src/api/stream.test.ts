import { it, expect, vi } from "vitest"
import { consume } from "./stream"

const frame = (event: string, data: unknown) =>
  "event: " + event + "\ndata: " + JSON.stringify(data) + "\n\n"
const token = frame("token", { delta: "Hello 文🙂" })
const done = frame("done", { outcome: "generated", message_id: "m1" })
const observer = () => ({ thread: vi.fn(), stage: vi.fn(), delta: vi.fn() })
const headers = { "content-type": "text/event-stream; charset=utf-8" }
function run(text: string) {
  return consume(new Response(text, { headers }), new AbortController().signal, observer())
}
it("parses byte-split UTF-8, CRLF, comments, multi-line data, and multiple events", async () => {
  const events =
    ':keep-alive\n\nevent: status\ndata: {\ndata: "stage":"guard"}\n\n' +
    frame("sources", []) +
    token +
    done
  const stream = new ReadableStream({
    start(out) {
      for (const byte of new TextEncoder().encode(events.replaceAll("\n", "\r\n")))
        out.enqueue(Uint8Array.of(byte))
      out.close()
    },
  })
  const received = observer()
  await expect(
    consume(new Response(stream, { headers }), new AbortController().signal, received),
  ).resolves.toEqual({ message_id: "m1", outcome: "generated", sources: [] })
  expect(received.stage).toHaveBeenCalledWith("guard")
  expect(received.delta).toHaveBeenCalledWith("Hello 文🙂")
})
it.each(["policy_refusal", "conversation", "insufficient_evidence", "generated"])(
  "recognizes a delivered %s",
  async (outcome) => {
    await expect(run(token + frame("done", { message_id: "m", outcome }))).resolves.toMatchObject({
      outcome,
    })
  },
)
it.each([
  token,
  done,
  token + done.trimEnd(),
  token + frame("done", { message_id: "", outcome: "generated" }),
  token + frame("done", { message_id: "id", outcome: "unknown" }),
  token + "event: token\ndata: {\n\n",
  frame("token", { delta: 4 }) + done,
])("rejects an incomplete or invalid stream %#", async (text) => {
  await expect(run(text)).rejects.toThrow()
})
it("stops at the first terminal error, never displaying a diagnostic", async () => {
  await expect(
    run(
      token +
        frame("error", { code: "guard_unavailable", retryable: true, message: "server secret" }) +
        done,
    ),
  ).rejects.toThrow("Safety checks are unavailable. Try again later.")
})
it("requires the stream content type", async () => {
  await expect(
    consume(new Response(token + done), new AbortController().signal, observer()),
  ).rejects.toThrow("Expected a stream")
})
it("cancels pending reads, including after partial output", async () => {
  const cancel = vi.fn()
  const stream = new ReadableStream({
    start(out) {
      out.enqueue(new TextEncoder().encode(token))
    },
    cancel,
  })
  const controller = new AbortController()
  const events = observer()
  const result = consume(new Response(stream, { headers }), controller.signal, events)
  await vi.waitFor(() => expect(events.delta).toHaveBeenCalled())
  controller.abort()
  await expect(result).rejects.toThrow()
  expect(cancel).toHaveBeenCalledOnce()
})
it("retains only declared source fields from the SSE source event", async () => {
  const item = {
    id: "ref",
    source: "guide.md",
    section: "Setup",
    page: null,
    snippet: "Install here.",
  }
  const result = await run(
    frame("sources", [{ ...item, chunk_index: 3, score: 1, content: "private" }]) +
      frame("trace", { context_sent_to_llm: "private" }) +
      token +
      frame("done", {
        message_id: "answer",
        outcome: "generated",
        cited_source_ids: ["ref"],
        invalid_citation_numbers: [8],
        sources: [{ source: "fake" }],
      }),
  )
  expect(result.sources).toEqual([item])
  expect(result.cited_source_ids).toEqual(["ref"])
  expect(result.invalid_citation_numbers).toEqual([8])
  expect(JSON.stringify(result)).not.toContain("private")
})
it("rejects ambiguous or malformed source events", async () => {
  await expect(run(frame("sources", []) + frame("sources", []) + token + done)).rejects.toThrow()
  await expect(run(frame("sources", [{ source: "fake" }]) + token + done)).rejects.toThrow()
})
it("accepts zero server timings and discards trace-only diagnostics", async () => {
  const result = await run(
    frame("trace", { retrieved_docs: [{ score: 0.5, source: "unapproved" }] }) +
      token +
      frame("done", {
        message_id: "m",
        outcome: "generated",
        retrieval_mode: "rrf",
        latency_ms: 25,
        time_to_first_token_ms: 0,
        rerank_score: 0.7,
        trace: "restricted",
        usage: { secret: "private" },
      }),
  )
  expect(result).toEqual({
    message_id: "m",
    outcome: "generated",
    retrieval_mode: "rrf",
    latency_ms: 25,
    time_to_first_token_ms: 0,
    sources: [],
  })
})
it("ignores invalid optional diagnostics without discarding an answer", async () => {
  const result = await run(
    token +
      frame("done", {
        message_id: "m",
        outcome: "generated",
        latency_ms: -1,
        time_to_first_token_ms: "private",
        retrieval_mode: "restricted",
      }),
  )
  expect(result).toEqual({ message_id: "m", outcome: "generated", sources: [] })
})
