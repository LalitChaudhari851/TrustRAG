import {
  useCallback,
  useLayoutEffect,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react"
import { useNavigate, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { Menu, PanelRight, Settings2, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Modal } from "@/components/ui/modal"
import { checkReadiness } from "@/api/access"
import { Appearance } from "@/features/appearance/appearance"
import { useAuth } from "@/features/auth/context"
import { Sidebar } from "./sidebar"
import { Chat } from "@/features/chat/chat"
import { Evidence } from "@/features/chat/evidence"
import type { EvidenceSet, OpenEvidence } from "@/features/chat/citations"
import { SavedConversation } from "./reading"
import { DeleteConversation } from "./delete-conversation"
import type { Summary } from "@/api/access"
import "./conversations.css"

function subscribe(callback: () => void) {
  window.addEventListener("resize", callback)
  return () => window.removeEventListener("resize", callback)
}
function width() {
  return window.innerWidth
}

function Health() {
  const ready = useQuery({
    queryKey: ["ready"],
    queryFn: ({ signal }) => checkReadiness(signal),
    networkMode: "always",
  })
  const label = ready.isFetching ? "Checking API" : ready.isSuccess ? "API ready" : "Not ready"
  return (
    <button
      className="health"
      data-ready={ready.isSuccess}
      title="Recheck index and storage readiness"
      onClick={() => void ready.refetch()}
      disabled={ready.isFetching}
    >
      <span aria-hidden />
      <span aria-live="polite">{label}</span>
    </button>
  )
}

export function Workspace() {
  const { connection } = useAuth()
  const { threadId } = useParams()
  const navigate = useNavigate()
  const [live, setLive] = useState<string>()
  const [draft, setDraft] = useState(0)
  const previousThread = useRef(threadId)
  const [deleting, setDeleting] = useState<Summary>()
  const [busy, setBusy] = useState(false)
  const [retryAt, setRetryAt] = useState(0)
  const showChat = !threadId || threadId === live
  useEffect(() => {
    if (!showChat) setLive(undefined)
  }, [showChat])
  const size = useSyncExternalStore(subscribe, width)
  const [panel, setPanel] = useState<"menu" | "settings" | "evidence" | null>(null)
  const [latest, setLatest] = useState<EvidenceSet>()
  const [selected, setSelected] = useState<{ set: EvidenceSet; number: number; revision: number }>()
  const origin = useRef<HTMLButtonElement | null>(null)
  const open = useCallback<OpenEvidence>((set, number, button) => {
    origin.current = button
    button.focus({ preventScroll: true })
    setSelected((previous) => ({ set, number, revision: (previous?.revision ?? 0) + 1 }))
    setPanel("evidence")
  }, [])
  const trigger = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const list = useQuery({
    queryKey: ["threads", connection!.generation],
    queryFn: ({ signal }) => connection!.threads(signal),
    networkMode: "always",
  })
  const items = list.isError ? [] : (list.data ?? [])
  const current = items.find((item) => item.id === threadId)
  const narrow = size < 900
  const docked = size >= 1200
  const evidence = panel === "evidence"
  const close = () => {
    setPanel(null)
    setSelected(undefined)
    origin.current = null
  }
  useEffect(() => {
    document.title = "Workspace · TrustRAG"
    if (!main.current?.contains(document.activeElement))
      main.current?.focus({ preventScroll: true })
  }, [threadId])
  useEffect(() => {
    if (!narrow && panel === "menu") setPanel(null)
  }, [narrow, panel])
  useLayoutEffect(() => {
    setDeleting(undefined)
    // Keep the live stream mounted until the router has left its URL.
    if (!threadId && previousThread.current) {
      setLive(undefined)
      setDraft((value) => value + 1)
    }
    previousThread.current = threadId
    setPanel((current) => (current === "evidence" ? null : current))
    setSelected(undefined)
    origin.current = null
  }, [threadId, draft])
  function resetChat() {
    close()
    void navigate("/chat", { replace: true })
  }
  const chatProps = {
    open,
    onLatest: setLatest,
    onBusy: setBusy,
    onUnavailable: resetChat,
    onSync: close,
    retryAt,
    onWait: setRetryAt,
    onCheckList: () => {
      void list.refetch()
      if (narrow) setPanel("menu")
      else document.querySelector<HTMLInputElement>(".filter input")?.focus()
    },
    onCreated: (id: string) => {
      setLive(id)
      void navigate("/chat/" + encodeURIComponent(id), { replace: true })
    },
  }
  const aside = (
    <Sidebar
      current={threadId}
      newChat={() => {
        if (!threadId) setDraft((value) => value + 1)
      }}
      items={items}
      remove={setDeleting}
      busy={busy}
      error={list.error}
      loading={list.isFetching}
      refresh={() => void list.refetch()}
      select={() => {
        close()
        requestAnimationFrame(() => main.current?.focus())
      }}
    />
  )
  function dismissEvidence() {
    const target = origin.current?.isConnected ? origin.current : trigger.current
    close()
    requestAnimationFrame(() => target?.focus({ preventScroll: true }))
  }
  const evidenceSet = selected?.set ?? latest
  const panelContent = (
    <Evidence
      key={(evidenceSet?.receipt.message_id ?? "empty") + "-" + (selected?.revision ?? 0)}
      set={evidenceSet}
      initial={selected?.number ?? 1}
      fromAnswer={!!selected}
      close={dismissEvidence}
    />
  )
  return (
    <div
      className="workspace"
      onKeyDown={(e) => {
        if (e.key === "Escape" && docked && evidence) dismissEvidence()
      }}
    >
      <a className="skip" href="#main">
        Skip to content
      </a>
      {!narrow && aside}
      <div className="desk">
        <header className="workspace-bar">
          {narrow && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setPanel("menu")}
              aria-label="Open conversations"
            >
              <Menu aria-hidden />
            </Button>
          )}
          {current ? (
            <h1 title={current.title} dir="auto">
              {current.title || "Untitled conversation"}
            </h1>
          ) : (
            <strong>{narrow ? "TrustRAG" : "Workspace"}</strong>
          )}
          <Health />
          <Button
            variant="ghost"
            size="icon"
            title="Appearance"
            aria-label="Appearance"
            aria-haspopup="dialog"
            onClick={() => setPanel("settings")}
          >
            <Settings2 aria-hidden />
          </Button>
          <Button
            ref={trigger}
            className="panel-switch"
            variant={evidence ? "outline" : "ghost"}
            aria-label="Evidence"
            aria-expanded={evidence}
            onClick={() => {
              if (evidence) close()
              else {
                origin.current = null
                setSelected(undefined)
                setPanel("evidence")
              }
            }}
          >
            <PanelRight aria-hidden />
            <span>Evidence</span>
          </Button>
        </header>
        <main ref={main} tabIndex={-1} id="main" className="reading-area">
          {showChat ? (
            <Chat key={"new-" + draft} {...chatProps} />
          ) : (
            <SavedConversation key={draft + ":" + threadId} id={threadId} {...chatProps} />
          )}
        </main>
      </div>
      {evidence &&
        (docked ? (
          <div className="dock">
            <Button
              variant="ghost"
              size="icon"
              className="dismiss"
              onClick={dismissEvidence}
              aria-label="Close evidence"
            >
              <X aria-hidden />
            </Button>
            {panelContent}
          </div>
        ) : (
          <Modal position="right" label="Evidence" close={dismissEvidence}>
            {panelContent}
          </Modal>
        ))}
      {panel === "menu" && narrow && (
        <Modal label="Conversations" position="left" close={close}>
          {aside}
        </Modal>
      )}
      {deleting && (
        <DeleteConversation
          item={deleting}
          close={() => setDeleting(undefined)}
          removed={() => {
            setDeleting(undefined)
            if (threadId === deleting.id) resetChat()
          }}
        />
      )}
      {panel === "settings" && (
        <Modal label="Appearance" position="center" close={close}>
          <Appearance />
        </Modal>
      )}
    </div>
  )
}
