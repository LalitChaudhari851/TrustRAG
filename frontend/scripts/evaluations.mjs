// Offline publication boundary. Never copy questions, answers, document names or traces.
import assert from "node:assert/strict"
import { readFileSync, writeFileSync } from "node:fs"
import prettier from "prettier"

const root = new URL("../../evals/generalization_20261213/", import.meta.url)
const read = (name) => JSON.parse(readFileSync(new URL(name + ".json", root), "utf8"))
const quality = read("quality")
const summary = read("summary")
const review = read("review")
const report = readFileSync(
  new URL("../../GENERALIZATION_AND_RELIABILITY.md", import.meta.url),
  "utf8",
)
assert.match(report, /^14 December 2026 /m)
const outcomes = ["refusal", "incorrect", "wrong_reason", "partial", "service_error"]

function snapshot(arm, dataset) {
  const scored = review[arm][dataset]
  const q = quality[arm][dataset]
  const metrics = summary[arm][dataset]
  const folder = arm + "/" + dataset + "/"
  const cases = read(folder + "fixture").cases
  const retrieved = read(folder + "retrieval").rows
  const ids = (rows) => rows.map((row) => row.id).sort()
  assert.deepEqual(ids(scored), ids(cases))
  assert.deepEqual(ids(retrieved), ids(cases))
  assert.equal(new Set(ids(scored)).size, scored.length)
  const positives = scored.filter((row) => row.positive)
  const pair = (rows, key) => [rows.filter((r) => r[key]).length, rows.length]
  assert.deepEqual(pair(scored, "success"), q.task)
  assert.deepEqual(pair(positives, "success"), q.correct)
  assert.deepEqual(pair(positives, "relevant"), q.relevant)
  for (const key of ["valid", "invalid", "supported", "unsupported"]) {
    assert.equal(
      scored.reduce((n, r) => n + r[key], 0),
      q[key],
    )
    assert(Number.isSafeInteger(q[key]) && q[key] >= 0)
  }
  const answerable = cases.filter((row) => row.gold.length)
  assert.deepEqual(ids(positives), ids(answerable))
  const recall =
    answerable.reduce((sum, row) => {
      const hits = retrieved.find((r) => r.id === row.id).final.slice(0, 5)
      const gold = [...new Set(row.gold)]
      return sum + gold.filter((id) => hits.includes(id)).length / gold.length
    }, 0) / answerable.length
  assert(Math.abs(recall - metrics.retrieval.metrics["final@5"].recall) < 1e-10)
  const ms = scored.map((row) => row.elapsed).sort((a, b) => a - b)
  const latency = [0.5, 0.95, 0.99].map((p) => Number(ms[Math.ceil(ms.length * p) - 1].toFixed(2)))
  assert.deepEqual([ms.length, ...latency], metrics.timing.total)
  const failures = scored
    .filter((r) => !r.success || r.invalid)
    .map((r) => {
      assert.match(r.id, dataset === "atlas" ? /^t\d{2}$/ : /^l\d{2}$/)
      const outcome = r.success ? "citation" : r.outcome
      assert(outcomes.includes(outcome) || outcome === "citation")
      return { id: r.id, outcome, invalid: r.invalid }
    })
  return {
    recall,
    correct: q.correct,
    relevant: q.relevant,
    task: q.task,
    citations: [q.valid, q.valid + q.invalid],
    support: [q.supported, q.supported + q.unsupported],
    latency,
    failures,
  }
}
const runs = ["atlas", "lab"].map((dataset) => {
  assert.deepEqual(idsFor("baseline"), idsFor("candidate"))
  function idsFor(arm) {
    return review[arm][dataset].map((r) => r.id).sort()
  }
  return {
    dataset,
    reported: "2026-12-14",
    baseline: snapshot("baseline", dataset),
    candidate: snapshot("candidate", dataset),
  }
})
const file = new URL("../public/evaluations.json", import.meta.url)
const output = await prettier.format(JSON.stringify(runs), { parser: "json", printWidth: 100 })
if (process.argv.includes("--check")) {
  if (readFileSync(file, "utf8").replaceAll("\r\n", "\n") !== output)
    throw new Error("Historical snapshot changed. Review the publication before updating.")
} else writeFileSync(file, output)
