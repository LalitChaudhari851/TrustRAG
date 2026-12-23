import type { Thread } from "@/api/contracts"
import type { Turn } from "./use-chat"

// Match durable replies by parent, and only pair adjacent messages in legacy history.
export function restoreTurns(messages: Thread["messages"]): Turn[] {
  const turns: Turn[] = []
  const questions = new Map<string, number>()
  let previous: string | undefined
  for (const message of messages) {
    if (message.role === "user") {
      questions.set(message.id, turns.length)
      previous =
        message.turn_status === "failed" || message.turn_status === "pending"
          ? undefined
          : message.id
      turns.push({
        question: message.content,
        answer: "",
        state: {
          kind: "incomplete",
          reason:
            message.turn_status === "pending"
              ? "Awaiting a saved reply."
              : message.turn_status === "failed"
                ? "The previous response did not finish."
                : "No reply was saved.",
        },
      })
      continue
    }
    const parent = message.reply_to ?? previous
    const position = parent ? questions.get(parent) : undefined
    const reply: Turn = {
      question: position === undefined ? "" : turns[position]!.question,
      answer: message.content,
      state: { kind: "done", receipt: { message_id: message.id, sources: message.sources ?? [] } },
    }
    if (position === undefined) turns.push(reply)
    else turns[position] = reply
    if (parent) questions.delete(parent)
    previous = undefined
  }
  return turns
}
