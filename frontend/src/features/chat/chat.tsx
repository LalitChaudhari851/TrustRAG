import { ResponseState } from "./response-state"
import { lazy, useEffect, memo, Suspense, useLayoutEffect, useRef, useState } from "react"
import {
  ArrowDown,
  ArrowUp,
  BookOpen,
  FileSearch,
  Square,
  LoaderCircle,
  RefreshCw,
  PencilLine,
  Terminal,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { chatRequest, type Thread } from "@/api/contracts"
import { useChat, type Turn } from "./use-chat"
import "./chat.css"

import type { EvidenceSet, OpenEvidence } from "./citations"
const Content = lazy(async () => ({ default: (await import("./answer")).Content }))
function useWait(until: number) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    setNow(Date.now())
    if (until <= Date.now()) return
    const timer = setInterval(() => {
      setNow(Date.now())
      if (Date.now() >= until) clearInterval(timer)
    }, 1000)
    return () => clearInterval(timer)
  }, [until])
  return Math.max(0, Math.ceil((until - now) / 1000))
}
const Exchange = memo(function Exchange({ turn, open }: { turn: Turn; open: OpenEvidence }) {
  const { state, question, answer } = turn
  return (
    <article className="exchange">
      {question && (
        <p className="question" dir="auto">
          <span className="sr-only">You: </span>
          {question}
        </p>
      )}
      <h2>
        <img width="24" height="24" src="/mark.svg" alt="" />
        TrustRAG
      </h2>
      {answer && (
        <Suspense fallback={<div className="plain-answer">{answer}</div>}>
          <Content
            text={answer}
            references={
              state.kind === "done"
                ? { set: { receipt: state.receipt, question }, open }
                : undefined
            }
          />
        </Suspense>
      )}
      <ResponseState turn={turn} />
    </article>
  )
})
const suggestions = [
  [BookOpen, "Summarize the setup instructions."],
  [FileSearch, "What are the prerequisites?"],
  [Terminal, "How do I verify the installation?"],
] as const

export function Chat({
  onCreated,
  initial,
  onUnavailable,
  onBusy,
  onSync,
  onWait,
  retryAt,
  onCheckList,
  open,
  onLatest,
}: {
  initial?: Thread
  onUnavailable: () => void
  onBusy: (busy: boolean) => void
  onSync: () => void
  onWait: (until: number) => void
  retryAt: number
  onCheckList: () => void
  onCreated: (id: string) => void
  open: OpenEvidence
  onLatest: (set: EvidenceSet | undefined) => void
}) {
  const { turns, send, stop, busy, needsSync, canRefresh, checking, syncError, refresh, revision } =
    useChat(onCreated, initial, onUnavailable, onWait)
  const wait = useWait(retryAt)
  const blocked = needsSync || wait > 0
  const [syncStatus, setSyncStatus] = useState("")
  useLayoutEffect(() => {
    onBusy(busy || checking)
    return () => onBusy(false)
  }, [busy, checking, onBusy])
  const [text, setText] = useState("")
  const [away, setAway] = useState(false)
  const input = useRef<HTMLTextAreaElement>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const content = useRef<HTMLDivElement>(null)
  const follow = useRef(true)
  const empty = !turns.length
  const last = turns.at(-1)
  const receipt = last?.state.kind === "done" ? last.state.receipt : undefined
  const question = last?.question
  useLayoutEffect(() => {
    onLatest(receipt && question !== undefined ? { receipt, question } : undefined)
    return () => onLatest(undefined)
  }, [receipt, question, onLatest])
  const valid = chatRequest.safeParse({ q: text }).success
  const tooLong = !valid && !!text.trim()
  useLayoutEffect(() => {
    const area = input.current!
    area.style.height = "auto"
    area.style.height = area.scrollHeight + "px"
  }, [text])
  useLayoutEffect(() => {
    if (empty) return
    const box = scroller.current!
    const observer = new ResizeObserver(() => {
      if (follow.current) box.scrollTop = box.scrollHeight
    })
    observer.observe(content.current!)
    observer.observe(box)
    return () => observer.disconnect()
  }, [empty])
  function latest() {
    follow.current = true
    setAway(false)
    if (scroller.current) scroller.current.scrollTop = scroller.current.scrollHeight
  }
  function submit() {
    if (busy || !valid || blocked || Date.now() < retryAt) return
    setSyncStatus("")
    latest()
    void send(text)
    setText("")
    input.current?.focus()
  }
  async function checkHistory() {
    onSync()
    if (await refresh()) {
      setSyncStatus("Saved messages checked. Nothing was resent.")
      latest()
      input.current?.focus()
    }
  }
  const editable = last?.state.kind === "incomplete" && last.state.rejected
  return (
    <section className={empty ? "chat empty" : "chat"} aria-label="Chat">
      {empty ? (
        <div className="welcome">
          <img width="48" height="48" src="/mark.svg" alt="" />
          <h1>What would you like to explore?</h1>
        </div>
      ) : (
        <div
          ref={scroller}
          className="transcript"
          role="region"
          aria-label="Messages"
          tabIndex={0}
          onScroll={(event) => {
            const box = event.currentTarget
            follow.current = box.scrollHeight - box.scrollTop - box.clientHeight < 70
            setAway(!follow.current)
          }}
        >
          <div ref={content} className="chat-width">
            {turns.map((turn, i) => (
              <Exchange key={revision + "-" + i} turn={turn} open={open} />
            ))}
          </div>
        </div>
      )}
      <div className="chat-width controls">
        {away && (
          <Button variant="outline" className="jump" onClick={latest}>
            <ArrowDown aria-hidden />
            Jump to latest
          </Button>
        )}
        {needsSync && (
          <div className="sync-notice">
            <span role="status">
              {syncError ||
                (canRefresh
                  ? "Check saved messages before continuing."
                  : "Delivery is uncertain. Check recent chats before starting another.")}
            </span>
            <Button
              size="sm"
              variant="outline"
              aria-disabled={checking}
              onClick={() => {
                if (!checking) {
                  if (canRefresh) void checkHistory()
                  else onCheckList()
                }
              }}
            >
              {checking ? (
                <LoaderCircle aria-hidden className="animate-spin" />
              ) : (
                <RefreshCw aria-hidden />
              )}
              {checking ? "Checking…" : canRefresh ? "Check history" : "Check recent chats"}
            </Button>
          </div>
        )}
        {syncStatus && (
          <p className="sync-result" role="status">
            {syncStatus}
          </p>
        )}
        {editable && last && !text && (
          <div className="sync-notice">
            <span>No answer was started.</span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setText(last.question)
                input.current?.focus()
              }}
            >
              <PencilLine aria-hidden />
              Edit question
            </Button>
          </div>
        )}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            submit()
          }}
        >
          <textarea
            readOnly={needsSync}
            rows={1}
            ref={input}
            value={text}
            onChange={(e) => setText(e.target.value)}
            spellCheck={false}
            placeholder={needsSync ? "Waiting for a history check…" : "Ask about your documents…"}
            aria-label="Draft a question"
            aria-describedby="composer-hint"
            aria-invalid={tooLong}
            onKeyDown={(event) => {
              if (
                event.key === "Enter" &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing &&
                event.keyCode !== 229
              ) {
                event.preventDefault()
                if (!event.repeat) submit()
              }
            }}
          />
          <div className="row">
            <span id="composer-hint" aria-live={wait ? "off" : "polite"}>
              {wait
                ? "Send available in " + wait + "s"
                : needsSync
                  ? "Sending paused"
                  : busy
                    ? "You can draft your next question"
                    : tooLong
                      ? "Use at most 8,000 characters."
                      : "Enter to send · Shift + Enter for a new line"}
            </span>
            {busy ? (
              <Button
                key="stop"
                onClick={() => {
                  stop()
                  input.current?.focus()
                }}
              >
                <Square fill="currentColor" aria-hidden />
                Stop
              </Button>
            ) : (
              <Button
                key="send"
                type="submit"
                size="icon"
                disabled={!valid || blocked}
                aria-label="Send message"
              >
                <ArrowUp aria-hidden />
              </Button>
            )}
          </div>
        </form>
        {empty && (
          <div className="suggestions">
            {suggestions.map(([Icon, label]) => (
              <button
                key={label}
                type="button"
                onClick={() => {
                  setText(label)
                  input.current?.focus()
                }}
              >
                <Icon size={17} aria-hidden />
                {label}
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
