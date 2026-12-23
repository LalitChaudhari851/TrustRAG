import { useEffect, useRef, useState } from "react"
import { ArrowLeft, BookOpenText, ChevronRight, FileText, ListOrdered } from "lucide-react"
import { Button } from "@/components/ui/button"
import { citedNumbers, type EvidenceSet } from "./citations"
import "./evidence.css"

function timing(value: number | null | undefined) {
  return value == null ? "Unavailable" : value.toLocaleString("en-US") + " ms"
}
function Insights({ set, position }: { set: EvidenceSet; position?: number }) {
  const { receipt } = set
  const mode = receipt.retrieval_mode
  return (
    <details className="insights">
      <summary>
        <ListOrdered size={16} aria-hidden />
        Retrieval insights
        <ChevronRight size={16} aria-hidden />
      </summary>
      <dl>
        {position && (
          <>
            <dt>Evidence order</dt>
            <dd>
              {position} of {receipt.sources.length}
            </dd>
          </>
        )}
        <dt>Retrieval mode</dt>
        <dd>
          {mode ? { tinybert: "TinyBERT", rrf: "RRF", fusion: "Fusion" }[mode] : "Unavailable"}
        </dd>
        <dt>First token</dt>
        <dd>{timing(receipt.time_to_first_token_ms)}</dd>
        <dt>Server total</dt>
        <dd>{timing(receipt.latency_ms)}</dd>
        <dt>Search and rerank scores</dt>
        <dd>Unavailable</dd>
        <dt>Per-stage latency</dt>
        <dd>Unavailable</dd>
      </dl>
      <p>
        {receipt.outcome
          ? "Timings come from this response. Evidence order follows the passages returned to chat."
          : "Saved history retains passage order but omits timing and scoring details."}
      </p>
    </details>
  )
}

export function Evidence({
  set,
  initial,
  close,
  fromAnswer,
}: {
  set: EvidenceSet | undefined
  initial: number
  close: () => void
  fromAnswer: boolean
}) {
  const [number, select] = useState(initial)
  const selected = useRef<HTMLElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const item = set?.receipt.sources[number - 1]
  const cited = set ? citedNumbers(set.receipt) : []
  useEffect(() => {
    if (list.current) list.current.scrollTop = 0
    selected.current?.focus({ preventScroll: true })
  }, [number, set])
  return (
    <aside aria-label="Source evidence" className="evidence-pane">
      <h2>
        <BookOpenText size={18} aria-hidden />
        Evidence
      </h2>
      {item && set ? (
        <div className="evidence-list" ref={list}>
          <p className="context-question" dir="auto">
            {set.question}
          </p>
          <article
            className="passage"
            tabIndex={-1}
            ref={selected}
            aria-labelledby="passage-title"
            aria-describedby="passage-text"
          >
            <div className="passage-label">
              <span className="ref-number">{number}</span>
              {cited.includes(number) ? "Cited passage" : "Retrieved passage"}
            </div>
            <h3 id="passage-title" dir="auto">
              {item.source}
            </h3>
            <p className="location">
              {[item.section, item.page != null ? "Page " + item.page : ""]
                .filter((text, i, all) => text && all.indexOf(text) === i)
                .join(" · ")}
            </p>
            <blockquote id="passage-text" dir="auto">
              {item.snippet || "No excerpt returned."}
            </blockquote>
            {item.id && (
              <p className="evidence-id">
                Evidence ID <bdi>{item.id}</bdi>
              </p>
            )}
          </article>
          <Insights set={set} position={number} />
          {set.receipt.sources.length > 1 && (
            <section aria-label="Other passages">
              <h4>Other passages</h4>
              {set.receipt.sources.map((source, i) =>
                i + 1 === number ? null : (
                  <button
                    key={i}
                    type="button"
                    className="passage-link"
                    onClick={() => select(i + 1)}
                  >
                    <span className="ref-number">{i + 1}</span>
                    <span>
                      <bdi>{source.source}</bdi>
                      <small>
                        {[source.section, source.page != null ? "Page " + source.page : ""]
                          .filter((text, i, all) => text && all.indexOf(text) === i)
                          .join(" · ")}
                      </small>
                      {cited.includes(i + 1) && <small className="cited">Cited</small>}
                    </span>
                    <ChevronRight size={16} aria-hidden />
                  </button>
                ),
              )}
            </section>
          )}
        </div>
      ) : (
        <div className="evidence-empty">
          <FileText aria-hidden size={24} />
          <h3>{set ? "No passages returned" : "No answer selected"}</h3>
          <p>
            {set
              ? "This answer has no source excerpts."
              : "Choose a citation or open the sources below a completed answer."}
          </p>
          {set && <Insights set={set} />}
        </div>
      )}
      {fromAnswer && (
        <footer>
          <Button variant="outline" onClick={close}>
            <ArrowLeft aria-hidden />
            Back to answer
          </Button>
        </footer>
      )}
    </aside>
  )
}
