import { z } from "zod"

const count = z.number().int().nonnegative()
const pair = z.tuple([count, count.positive()]).refine(([hits, n]) => hits <= n)
const ms = z.number().nonnegative()
const failure = z.strictObject({
  id: z.string().regex(/^[tl]\d{2}$/),
  outcome: z.enum(["refusal", "partial", "wrong_reason", "service_error", "incorrect", "citation"]),
  invalid: count,
})
const arm = z
  .strictObject({
    recall: z.number().min(0).max(1),
    correct: pair,
    relevant: pair,
    citations: pair,
    support: pair,
    task: pair,
    latency: z.tuple([ms, ms, ms]),
    failures: z.array(failure),
  })
  .refine(
    (a) =>
      a.latency[0] <= a.latency[1] &&
      a.latency[1] <= a.latency[2] &&
      a.correct[1] === a.relevant[1] &&
      a.correct[1] <= a.task[1] &&
      a.failures.filter((f) => f.outcome !== "citation").length === a.task[1] - a.task[0],
  )
export const snapshots = z.array(
  z
    .strictObject({
      dataset: z.enum(["atlas", "lab"]),
      reported: z.iso.date(),
      baseline: arm,
      candidate: arm,
    })
    .refine(
      ({ baseline: b, candidate: c }) => b.task[1] === c.task[1] && b.correct[1] === c.correct[1],
    ),
)
export type Snapshot = z.infer<typeof snapshots>[number]
export type Arm = Snapshot["candidate"]

export async function loadSnapshots(signal: AbortSignal) {
  const response = await fetch("/evaluations.json", {
    signal,
    mode: "same-origin",
    redirect: "error",
    credentials: "omit",
    referrerPolicy: "no-referrer",
  })
  if (!response.ok) throw new Error("Missing evaluation snapshot")
  return snapshots.parse(await response.json())
}

export const pct = (rate: number) => rate.toFixed(2) + "%"
export const seconds = (value: number) => (value / 1000).toFixed(3) + " s"
const rate = ([hits, total]: [number, number]) => (100 * hits) / total
export function compare({ baseline: b, candidate: c }: Snapshot) {
  function metric(
    label: string,
    key: "correct" | "relevant" | "citations" | "support" | "task",
    unit: string,
  ) {
    return {
      label,
      baseline: rate(b[key]),
      candidate: rate(c[key]),
      unit,
      baseN: b[key].join("/"),
      candidateN: c[key].join("/"),
    }
  }
  const quality = [
    {
      label: "Recall@5",
      baseline: b.recall * 100,
      candidate: c.recall * 100,
      unit: "answerable questions",
      baseN: "n = " + b.correct[1],
      candidateN: "n = " + c.correct[1],
    },
    metric("Correctness", "correct", "answerable questions"),
    metric("Relevance", "relevant", "answerable questions"),
    metric("Citation accuracy", "citations", "inline references"),
    metric("Factual support", "support", "claims"),
    metric("Task success", "task", "tasks"),
  ]
  const latency = (["P50", "P95", "P99"] as const).map((label, i) => ({
    label,
    baseline: b.latency[i]!,
    candidate: c.latency[i]!,
    unit: "tasks",
    baseN: "n = " + b.task[1],
    candidateN: "n = " + c.task[1],
  }))
  return { quality, latency }
}
