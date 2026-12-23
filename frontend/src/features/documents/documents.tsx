import { useLayoutEffect, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, Navigate } from "react-router-dom"
import {
  ArrowLeft,
  CheckCircle2,
  CircleAlert,
  CloudUpload,
  FileText,
  LoaderCircle,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react"
import { WorkspaceHeader } from "@/components/workspace-header"
import { Button } from "@/components/ui/button"
import { Modal } from "@/components/ui/modal"
import { errorText } from "@/api/access"
import { type LibraryItem } from "@/api/contracts"
import { useAuth } from "@/features/auth/context"

const labels = {
  uploading: "Uploading",
  indexing: "Indexing",
  ready: "Ready",
  failed: "Ingestion failed",
  cleanup_required: "Cleanup required",
}
const active = (item: LibraryItem) => item.status === "uploading" || item.status === "indexing"
function bytes(n: number) {
  if (n < 1024) return n + " B"
  return n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(2) + " MiB"
}
function Status({ item }: { item: LibraryItem }) {
  const pending = active(item)
  const Icon = pending ? LoaderCircle : item.status === "ready" ? CheckCircle2 : CircleAlert
  const percent = Math.floor((item.received / item.size) * 100)
  return (
    <div
      className={
        pending
          ? "text-muted-foreground"
          : item.status === "ready"
            ? "text-primary"
            : "text-[var(--warning)]"
      }
    >
      <span className="flex items-center gap-1.5 text-sm font-medium">
        <Icon aria-hidden size={15} className={pending ? "animate-spin" : ""} />
        {labels[item.status]}
        {item.status === "uploading" && " " + percent + "%"}
      </span>
      {item.status === "uploading" && (
        <progress
          aria-label={"Received " + item.name}
          className="h-1 w-28 accent-primary"
          value={item.received}
          max={item.size}
        />
      )}
    </div>
  )
}

export function Component() {
  const { connection } = useAuth()
  const [filter, setFilter] = useState("")
  const [drag, setDrag] = useState(false)
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [target, setTarget] = useState<LibraryItem>()
  const controller = useRef<AbortController>()
  const picker = useRef<HTMLInputElement>(null)
  const main = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    document.title = "Documents · TrustRAG"
    main.current?.focus()
    return () => controller.current?.abort()
  }, [])
  const query = useQuery({
    queryKey: ["documents", connection?.generation],
    queryFn: ({ signal }) => connection!.documents(signal),
    enabled: !!connection?.canManageDocuments,
    gcTime: 0,
    retry: false,
    networkMode: "always",
    refetchInterval: ({ state }) => (busy === "upload" || state.data?.some(active) ? 1500 : false),
  })
  if (!connection?.canManageDocuments) return <Navigate to="/chat" replace />
  const items = query.data ?? []
  const results = items.filter((item) =>
    item.name.toLowerCase().includes(filter.trim().toLowerCase()),
  )
  const locked = !!busy || items.some(active)
  async function change(file?: File) {
    if (!connection || controller.current || locked || (!file && !target)) return
    const action = new AbortController()
    controller.current = action
    setError("")
    setNotice("")
    setBusy(file ? "upload" : "delete")
    try {
      if (file) {
        setFilter("")
        const item = await connection.upload(file, action.signal)
        if (item.status === "ready") setNotice(item.name + " is ready for chat.")
        else setError("Indexing did not finish. Delete the entry before uploading again.")
      } else if (target) {
        await connection.deleteDocument(target.id, action.signal)
        setNotice(target.name + " was removed from retrieval.")
      }
    } catch (err) {
      if (!action.signal.aborted) setError(errorText(err))
    } finally {
      if (!action.signal.aborted) {
        setTarget(undefined)
        await query.refetch()
        controller.current = undefined
        setBusy("")
      }
    }
  }
  function choose(files: FileList | null) {
    if (locked || !files?.length) return
    const file = files[0]!
    setNotice("")
    if (
      files.length !== 1 ||
      !file.size ||
      file.size > 4194304 ||
      !/^[A-Za-z0-9][A-Za-z0-9_ .()-]{0,110}\.(pdf|docx|txt)$/i.test(file.name) ||
      file.name.includes("..")
    ) {
      setError(
        "Choose one nonempty PDF, DOCX or TXT file up to 4 MiB with a short, simple file name.",
      )
      return
    }
    void change(file)
  }
  return (
    <>
      <WorkspaceHeader />
      <main ref={main} id="main" tabIndex={-1} className="text-sm">
        <Link
          className="mb-5 inline-flex items-center gap-2 text-muted-foreground hover:text-foreground"
          to="/chat"
        >
          <ArrowLeft size={16} aria-hidden />
          Back to chat
        </Link>
        <h1>Documents</h1>
        <p className="mt-2 text-muted-foreground">
          Manage uploads for this workspace. Only ready documents are searchable in chat.
        </p>
        <div
          className={
            "my-6 flex flex-col items-center gap-4 rounded-xl border border-dashed px-5 py-7 sm:flex-row sm:px-7 " +
            (drag ? "border-primary bg-[var(--selection)]" : "border-border bg-[var(--rail)]")
          }
          onDragOver={(e) => {
            e.preventDefault()
            setDrag(!locked)
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDrag(false)
            choose(e.dataTransfer.files)
          }}
        >
          <CloudUpload size={26} aria-hidden className="text-primary" />
          <div className="text-center sm:text-left">
            <strong className="text-base font-medium">Drop a document here</strong>
            <p className="mt-1 text-muted-foreground">PDF, DOCX or UTF-8 TXT · Up to 4 MiB</p>
          </div>
          <input
            type="file"
            ref={picker}
            hidden
            accept=".pdf,.docx,.txt"
            onChange={(e) => {
              choose(e.target.files)
              e.target.value = ""
            }}
          />
          <Button
            className="h-10 sm:ml-auto"
            disabled={locked}
            onClick={() => picker.current?.click()}
          >
            Choose file
          </Button>
        </div>
        {busy === "upload" && !items.some(active) && (
          <div className="mb-4 flex gap-3" role="status">
            <progress className="w-20" aria-label="Upload request" />
            Waiting for server confirmation…
          </div>
        )}
        {notice && (
          <p role="status" className="mb-4 text-primary [overflow-wrap:anywhere]">
            {notice}
          </p>
        )}
        {(error || query.error) && (
          <p role="alert" className="mb-4 text-[var(--warning)]">
            {error || errorText(query.error)}
          </p>
        )}
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <h2 className="mr-auto text-base font-semibold">
            Uploads <span className="ml-1 text-muted-foreground">{query.data && items.length}</span>
          </h2>
          <label className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-border px-3 py-2 text-muted-foreground sm:max-w-72">
            <Search size={16} aria-hidden className="shrink-0" />
            <input
              type="search"
              className="min-w-0 flex-1 text-foreground"
              placeholder="Search files"
              aria-label="Search files"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
          </label>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Refresh documents"
            disabled={query.isFetching}
            onClick={() => {
              setError("")
              void query.refetch()
            }}
          >
            <RefreshCw aria-hidden className={query.isFetching ? "animate-spin" : ""} />
          </Button>
        </div>
        {query.isPending ? (
          <p role="status">Loading documents…</p>
        ) : (
          !query.isError &&
          (results.length ? (
            <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border">
              {results.map((item) => (
                <li
                  key={item.id}
                  className="grid grid-cols-[auto_1fr_auto] items-center gap-x-3 gap-y-2 px-3 py-4 sm:grid-cols-[auto_1fr_11rem_auto] sm:px-5"
                >
                  <FileText size={21} className="text-muted-foreground" aria-hidden />
                  <div className="min-w-0">
                    <strong className="font-medium [overflow-wrap:anywhere]">{item.name}</strong>
                    <p className="mt-1 text-xs leading-5 text-muted-foreground">
                      {item.name.split(".").pop()?.toUpperCase()} · {bytes(item.size)} ·{" "}
                      {new Date(item.created_at).toLocaleDateString()}
                      {item.chunks > 0 &&
                        " · " + item.chunks + (item.chunks === 1 ? " chunk" : " chunks")}
                    </p>
                  </div>
                  <div
                    className="col-start-2 row-start-2 sm:col-start-3 sm:row-start-1"
                    role="status"
                  >
                    <Status item={item} />
                  </div>
                  <Button
                    size="icon"
                    variant="ghost"
                    className="col-start-3 row-start-1 hover:text-[var(--warning)] sm:col-start-4"
                    disabled={locked}
                    aria-label={"Delete " + item.name}
                    onClick={() => setTarget(item)}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-xl border border-border py-10 text-center text-muted-foreground">
              {items.length ? "No matching documents." : "No documents uploaded yet."}
            </p>
          ))
        )}
      </main>
      {target && (
        <Modal
          label="Delete document"
          position="center"
          close={() => {
            if (!busy) setTarget(undefined)
          }}
        >
          <div className="conversation-form">
            <h2>Delete document?</h2>
            <p className="[overflow-wrap:anywhere]">
              Remove <strong>{target.name}</strong> from retrieval and delete its indexed passages.
              Existing conversations and their saved excerpts will remain.
            </p>
            <div>
              <Button disabled={!!busy} variant="outline" onClick={() => setTarget(undefined)}>
                Cancel
              </Button>
              <Button disabled={!!busy} className="confirm-delete" onClick={() => void change()}>
                {busy ? "Deleting…" : "Delete document"}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </>
  )
}
