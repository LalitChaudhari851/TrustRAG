import { useLayoutEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, ChartColumn, History, Table2, ChevronDown } from "lucide-react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts"
import { WorkspaceHeader } from "@/components/workspace-header"
import { Button } from "@/components/ui/button"
import { compare, loadSnapshots, pct, seconds, type Arm, type Snapshot } from "./snapshot"
import "./evaluations.css"

const names = { atlas: "Atlas · Holdout", lab: "Lab · Development" }
const issues = {
  partial: "Partial answer",
  refusal: "Refusal",
  wrong_reason: "Wrong refusal reason",
  service_error: "Service error",
  incorrect: "Incorrect answer",
  citation: "Citation gap",
}
// Public summaries from the Atlas report. These describe candidate cases only.
const notes: Record<string, string> = {
  t25: "A required source was missing from the first 30 results.",
  t50: "The guard blocked an answerable request.",
  t55: "A missing second source left two requested facts unanswered.",
  t58: "The guard rejected a question that needed an insufficient-evidence response.",
  t61: "The task passed, but the reference supported only part of the relationship.",
}
type Series = ReturnType<typeof compare>["quality"]
function Plot({ data, time = false }: { data: Series; time?: boolean }) {
  const format = time ? seconds : pct
  return (
    <div aria-hidden="true" className="plot" style={{ height: time ? 180 : 284 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          layout="vertical"
          data={data}
          barGap={4}
          margin={{ left: 0, right: time ? 68 : 62, bottom: 0, top: 0 }}
          accessibilityLayer={false}
        >
          <CartesianGrid horizontal={false} stroke="var(--border)" strokeDasharray="3 4" />
          <XAxis
            type="number"
            domain={time ? [0, "auto"] : [0, 100]}
            tickCount={time ? 4 : 5}
            tickFormatter={(v: number) => (time ? Number((v / 1000).toFixed(2)) + "s" : v + "%")}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
            height={22}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={time ? 37 : 105}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--foreground)", fontSize: 12 }}
            interval={0}
          />
          {(["baseline", "candidate"] as const).map((key) => (
            <Bar
              key={key}
              dataKey={key}
              barSize={time ? 13 : 10}
              fill={key === "baseline" ? "var(--baseline)" : "var(--primary)"}
              radius={[0, 3, 3, 0]}
              isAnimationActive={false}
            >
              <LabelList
                position="right"
                offset={6}
                fontSize={11}
                fill="var(--foreground)"
                formatter={(value) => format(Number(value))}
              />
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function ComparisonTable({ run }: { run: Snapshot }) {
  const { quality, latency } = compare(run)
  return (
    <table aria-label="Baseline and candidate measurements">
      <thead>
        <tr>
          <th scope="col">Metric</th>
          <th scope="col">Baseline</th>
          <th scope="col">Candidate</th>
        </tr>
      </thead>
      <tbody>
        {[quality, latency].map((rows, i) =>
          rows.map((row) => {
            const format = i ? seconds : pct
            return (
              <tr key={row.label}>
                <th scope="row">
                  {i ? "End-to-end " : ""}
                  {row.label}
                  <small>{row.unit}</small>
                </th>
                <td>
                  {format(row.baseline)}
                  <small>{row.baseN}</small>
                </td>
                <td>
                  {format(row.candidate)}
                  <small>{row.candidateN}</small>
                </td>
              </tr>
            )
          }),
        )}
      </tbody>
    </table>
  )
}

function FailureTable({ run }: { run: Snapshot }) {
  const [arm, setArm] = useState<"baseline" | "candidate">("candidate")
  const rows = run[arm].failures
  const failed = rows.filter((r) => r.outcome !== "citation").length
  function detail(row: Arm["failures"][number]) {
    if (arm === "candidate" && run.dataset === "atlas" && notes[row.id]) return notes[row.id]
    if (row.invalid) return "Includes an inaccurate reference."
    return {
      refusal: "An answerable request was declined.",
      wrong_reason: "The response declined for the wrong reason.",
      incorrect: "The response did not match the expected facts.",
      partial: "Some requested facts were missing.",
      service_error: "The request failed before a complete answer.",
      citation: "A reference did not fully support the claim.",
    }[row.outcome]
  }
  return (
    <section className="eval-panel cases" aria-labelledby="issues">
      <div className="eval-row">
        <div>
          <h2 id="issues">Failure review</h2>
          <p role="status">
            {failed} failed tasks
            {rows.length > failed
              ? " · " + (rows.length - failed) + " additional citation issue"
              : ""}
          </p>
        </div>
        <div className="options" role="group" aria-label="Failure review run">
          {(["baseline", "candidate"] as const).map((key) => (
            <button type="button" key={key} aria-pressed={arm === key} onClick={() => setArm(key)}>
              {key === "baseline" ? "Baseline" : "Candidate"}
            </button>
          ))}
        </div>
      </div>
      {rows.length ? (
        <table aria-label="Reviewed cases">
          <thead>
            <tr>
              <th scope="col">Case</th>
              <th scope="col">Finding</th>
              <th scope="col">Review notes</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <th scope="row">{row.id}</th>
                <td>{issues[row.outcome]}</td>
                <td>{detail(row)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="p-5">No failed cases recorded for this run.</p>
      )}
    </section>
  )
}

export function Dashboard({ runs }: { runs: Snapshot[] }) {
  const [selected, setSelected] = useState(0)
  const [table, setTable] = useState(false)
  const run = runs[selected] ?? runs[0]
  if (!run) return <p role="status">No historical evaluations are available.</p>
  const { baseline: b, candidate: c } = run
  const { quality, latency } = compare(run)
  return (
    <>
      <div className="eval-row report-line">
        <div className="dataset">
          <label>
            Dataset
            <select
              value={run.dataset}
              onChange={(e) => setSelected(runs.findIndex((r) => r.dataset === e.target.value))}
            >
              {runs.map((r) => (
                <option key={r.dataset} value={r.dataset}>
                  {names[r.dataset]}
                </option>
              ))}
            </select>
            <ChevronDown size={15} aria-hidden />
          </label>
          <span>
            {c.task[1]} tasks · {c.correct[1]} answerable
          </span>
        </div>
        <span>
          Reported{" "}
          <time dateTime={run.reported}>
            {new Date(run.reported).toLocaleDateString("en-GB", {
              day: "numeric",
              month: "short",
              year: "numeric",
              timeZone: "UTC",
            })}
          </time>
        </span>
      </div>
      <div className="eval-row compare-bar">
        <div className="keys">
          <span>Baseline</span>
          <span>Candidate</span>
        </div>
        <div className="options" role="group" aria-label="Display results">
          <button type="button" aria-pressed={!table} onClick={() => setTable(false)}>
            <ChartColumn size={15} aria-hidden />
            Charts
          </button>
          <button type="button" aria-pressed={table} onClick={() => setTable(true)}>
            <Table2 size={15} aria-hidden />
            Table
          </button>
        </div>
      </div>
      <div className={table ? "eval-panel numbers" : "sr-only"}>
        <ComparisonTable run={run} />
      </div>
      {!table && (
        <div className="eval-grid">
          <section className="eval-panel">
            <h2>Retrieval and answer quality</h2>
            <p>Higher is better · Rates use different denominators</p>
            <Plot data={quality} />
          </section>
          <section className="eval-panel">
            <h2>End-to-end latency</h2>
            <p>Lower is better · Single client, including failures</p>
            <Plot data={latency} time />
            <div className="reading-note">
              <strong>
                {c.task[0]} of {c.task[1]} tasks succeeded
              </strong>
              <p>
                Baseline completed {b.task[0]}. Candidate P95{" "}
                {c.latency[1] > b.latency[1] ? "rose" : "fell"} from {seconds(b.latency[1])} to{" "}
                {seconds(c.latency[1])}.
              </p>
            </div>
          </section>
        </div>
      )}
      <details className="methods">
        <summary>Measurement definitions and sources</summary>
        <p>
          Recall@5 averages the fraction of expected sources found among the first five final
          results for answerable questions. Correctness requires complete answers. Relevance
          requires covering the requested facts. These measures overlap.
        </p>
        <p>
          Citation accuracy counts valid inline references. Factual support counts supported claims
          among claims made. Task success includes appropriate abstentions. Latency uses
          nearest-rank percentiles for all {c.task[1]} requests.
        </p>
        <p>
          TrustRAG generalization and reliability assessment · {names[run.dataset]}. The quality,
          summary and case review files were checked against the archived retrieval labels. Both
          datasets are synthetic and evaluator-scored. The date refers to the report.
        </p>
      </details>
      <FailureTable run={run} />
    </>
  )
}

export function Component() {
  const main = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    document.title = "Evaluations · TrustRAG"
    main.current?.focus()
  }, [])
  const query = useQuery({
    queryKey: ["evaluation-snapshot"],
    queryFn: ({ signal }) => loadSnapshots(signal),
    staleTime: Infinity,
    retry: false,
    networkMode: "always",
  })
  return (
    <>
      <WorkspaceHeader />
      <main className="evaluations" id="main" ref={main} tabIndex={-1}>
        <Link
          to="/chat"
          className="inline-flex items-center gap-2 text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft size={16} aria-hidden />
          Back to chat
        </Link>
        <div className="eval-title">
          <h1>Evaluations</h1>
          <span>
            <History size={14} aria-hidden />
            Historical
          </span>
        </div>
        <p className="mb-5 text-muted-foreground">
          Archived synthetic benchmarks. These results do not measure live traffic or production
          performance.
        </p>
        {query.isPending ? (
          <p role="status">Loading benchmark results…</p>
        ) : query.isError ? (
          <div role="alert">
            Could not load the benchmark report.{" "}
            <Button variant="outline" onClick={() => void query.refetch()}>
              Retry
            </Button>
          </div>
        ) : (
          <Dashboard runs={query.data} />
        )}
      </main>
    </>
  )
}
