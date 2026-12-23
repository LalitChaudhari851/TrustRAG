import { useState } from "react"
import { Link } from "react-router-dom"
import {
  ChartNoAxesColumn,
  Files,
  LogOut,
  MessageSquare,
  RefreshCw,
  Search,
  SquarePen,
  Trash2,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Brand } from "@/components/identity"
import { errorText, type Summary } from "@/api/access"
import { useAuth } from "@/features/auth/context"

function groupDate(value: string) {
  const updated = new Date(value)
  const today = new Date()
  if (updated.toDateString() === today.toDateString()) return "Today"
  today.setDate(today.getDate() - 1)
  if (updated.toDateString() === today.toDateString()) return "Yesterday"
  return "Earlier"
}
type SidebarProps = {
  items: Summary[]
  current: string | undefined
  loading: boolean
  error: unknown
  refresh: () => void
  newChat: () => void
  select: () => void
  remove: (item: Summary) => void
  busy: boolean
}
export function Sidebar({
  items,
  current,
  loading,
  error,
  refresh,
  newChat,
  select,
  remove,
  busy,
}: SidebarProps) {
  const { signOut, connection } = useAuth()
  const [search, setSearch] = useState("")
  const filtered = items.filter((item) =>
    item.title.toLowerCase().includes(search.trim().toLowerCase()),
  )
  const groups = new Map<string, Summary[]>()
  for (const item of filtered) {
    const name = groupDate(item.updated_at)
    if (!groups.has(name)) groups.set(name, [])
    groups.get(name)!.push(item)
  }
  return (
    <aside className="sidebar" aria-label="Conversations">
      <Brand />
      <Button asChild className="h-11 justify-start">
        <Link
          onClick={() => {
            setSearch("")
            newChat()
            select()
          }}
          to="/chat"
        >
          <SquarePen aria-hidden />
          New chat
        </Link>
      </Button>
      {connection?.canManageDocuments && (
        <Button asChild variant="ghost" className="mt-2 justify-start">
          <Link to="/documents">
            <Files aria-hidden />
            Documents
          </Link>
        </Button>
      )}
      <Button asChild variant="ghost" className="mt-2 justify-start">
        <Link to="/evaluations">
          <ChartNoAxesColumn aria-hidden />
          Evaluations
        </Link>
      </Button>
      <label className="filter">
        <Search aria-hidden size={16} />
        <input
          type="search"
          placeholder="Search conversations"
          aria-label="Search conversations"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>
      <div className="row rail-label">
        Conversations
        <Button
          size="icon"
          variant="ghost"
          title="Refresh conversations"
          aria-label="Refresh conversations"
          disabled={loading}
          onClick={refresh}
        >
          <RefreshCw className={loading ? "animate-spin" : ""} aria-hidden />
        </Button>
      </div>
      <div className="thread-list" aria-busy={loading}>
        {error ? (
          <div role="alert">
            {errorText(error)}{" "}
            <button type="button" onClick={refresh} className="underline">
              Retry
            </button>
          </div>
        ) : loading && !items.length ? (
          <p role="status">Loading conversations…</p>
        ) : !filtered.length ? (
          <p role="status">{items.length ? "No matching titles." : "No conversations yet."}</p>
        ) : (
          Array.from(groups, ([label, list]) => (
            <section key={label}>
              <h2>{label}</h2>
              {list.map((item) => (
                <div className="thread-row" key={item.id}>
                  <Link
                    to={"/chat/" + encodeURIComponent(item.id)}
                    onClick={select}
                    aria-current={current === item.id ? "page" : undefined}
                  >
                    <MessageSquare aria-hidden size={15} />
                    <span dir="auto">{item.title || "Untitled conversation"}</span>
                  </Link>
                  <Button
                    size="icon"
                    variant="ghost"
                    className="remove-thread"
                    title="Delete conversation"
                    aria-label={"Delete " + (item.title || "Untitled conversation")}
                    disabled={current === item.id && busy}
                    onClick={() => remove(item)}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                </div>
              ))}
            </section>
          ))
        )}
      </div>
      <Button variant="ghost" className="sign-out" onClick={signOut}>
        <LogOut aria-hidden />
        Sign out
      </Button>
    </aside>
  )
}
