import { readFileSync } from "node:fs"
import { it, expect, vi } from "vitest"
import { loadSnapshots, snapshots, compare, pct, seconds } from "./snapshot"

const archive = snapshots.parse(JSON.parse(readFileSync("public/evaluations.json", "utf8")))

it("loads the bundled public snapshot without credentials", async () => {
  const fetcher = vi.fn().mockResolvedValue(Response.json(archive))
  vi.stubGlobal("fetch", fetcher)
  const signal = new AbortController().signal
  expect(await loadSnapshots(signal)).toEqual(archive)
  expect(fetcher).toHaveBeenCalledWith("/evaluations.json", {
    signal,
    credentials: "omit",
    redirect: "error",
    mode: "same-origin",
    referrerPolicy: "no-referrer",
  })
})
it("keeps per-question recall separate from pooled claim and citation counts", () => {
  const { quality, latency } = compare(archive[0]!)
  expect(quality.map((row) => pct(row.candidate))).toEqual([
    "98.18%",
    "94.55%",
    "94.55%",
    "98.57%",
    "100.00%",
    "93.75%",
  ])
  expect(quality.map((row) => row.candidateN)).toEqual([
    "n = 55",
    "52/55",
    "52/55",
    "69/70",
    "79/79",
    "60/64",
  ])
  expect(latency.map((row) => seconds(row.candidate))).toEqual(["0.729 s", "3.067 s", "4.408 s"])
  expect(archive[0]!.candidate.failures.filter((f) => f.outcome !== "citation")).toHaveLength(4)
  expect(archive[1]!.candidate.task).toEqual([26, 30])
})
it.each([
  { trace: "diagnostic" },
  { task: [1, 0] },
  { recall: 1.1 },
  { latency: [30, 20, 10] },
  { failures: [{ id: "t25", outcome: "refusal", invalid: 0, query: "private" }] },
])("rejects unexpected fields or invalid measurements", (patch) => {
  const run = archive[0]!
  expect(snapshots.safeParse([{ ...run, candidate: { ...run.candidate, ...patch } }]).success).toBe(
    false,
  )
})
