import { it, expect } from "vitest"
import { restoreTurns } from "./history"
import type { Thread } from "@/api/contracts"

const user = { id: "one", role: "user", content: "First", created_at: "t" } as const
const answer = { id: "answer", role: "assistant", content: "Reply [1]", created_at: "t" } as const
const source = { id: "s", source: "guide", section: "Start", snippet: "Hello" }
it("pairs replies by reply_to and preserves saved evidence without inventing an outcome", () => {
  const messages: Thread["messages"] = [
    user,
    { ...user, id: "two", content: "Second" },
    { ...answer, reply_to: "two", sources: [source] },
    { ...answer, id: "other", content: "A", reply_to: "one" },
  ]
  const result = restoreTurns(messages)
  expect(result.map((t) => [t.question, t.answer])).toEqual([
    ["First", "A"],
    ["Second", "Reply [1]"],
  ])
  expect(result[1]?.state).toEqual({
    kind: "done",
    receipt: { message_id: "answer", sources: [source] },
  })
})
it("handles legacy turns without pairing unrelated or unfinished requests", () => {
  const result = restoreTurns([
    user,
    answer,
    { ...user, id: "two", turn_status: "failed" },
    { ...user, id: "three", turn_status: "pending" },
    { ...answer, id: "orphan", reply_to: "other" },
  ])
  expect(result.map((t) => t.state.kind)).toEqual(["done", "incomplete", "incomplete", "done"])
  expect(result[3]?.question).toBe("")
})
