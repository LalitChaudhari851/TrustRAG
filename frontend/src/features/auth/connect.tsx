import { useEffect, useRef, useState, type FormEvent } from "react"
import { Navigate, useLocation } from "react-router-dom"
import {
  ArrowRight,
  ChevronDown,
  Eye,
  EyeOff,
  KeyRound,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Brand, ThemeControl } from "@/components/identity"
import { errorText } from "@/api/access"
import { useAuth } from "./context"

export function Connect() {
  const { connection, signIn, notice } = useAuth()
  const { state } = useLocation()
  const destination =
    state?.from === "/appearance" ||
    state?.from === "/components" ||
    state?.from === "/documents" ||
    state?.from === "/evaluations"
      ? state.from
      : "/chat"
  const [error, setError] = useState("")
  const [pending, setPending] = useState(false)
  const [reveal, setReveal] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    document.title = "Sign in · TrustRAG"
    const field = input.current
    field?.focus()
    const clear = () => {
      if (field) field.value = ""
    }
    window.addEventListener("pagehide", clear)
    return () => window.removeEventListener("pagehide", clear)
  }, [])
  if (connection) return <Navigate replace to={destination} />
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!input.current || pending) return
    setReveal(false)
    setPending(true)
    setError("")
    const request = signIn(input.current.value)
    input.current.value = ""
    try {
      await request
    } catch (error) {
      setError(errorText(error))
      input.current?.focus()
    } finally {
      setPending(false)
    }
  }
  const message = error || notice
  return (
    <main className="connect">
      <div className="splash">
        <Brand />
        <img className="passages" src="/passages.svg" alt="" />
        <div className="strap">
          <p>
            Answers grounded
            <br />
            in <em>your documents.</em>
          </p>
        </div>
      </div>
      <div className="access-pane">
        <header>
          <Brand />
          <ThemeControl />
        </header>
        <div className="sign-in">
          <h1>Sign in to TrustRAG</h1>
          <p>Enter your API key to access your workspace.</p>
          <form onSubmit={submit} autoComplete="off" aria-busy={pending}>
            <label htmlFor="key">API key</label>
            <div className="credential">
              <KeyRound aria-hidden size={18} />
              <input
                ref={input}
                id="key"
                required
                autoComplete="off"
                autoCapitalize="none"
                spellCheck={false}
                readOnly={pending}
                type={reveal ? "text" : "password"}
                placeholder="Enter your API key"
                aria-invalid={Boolean(error)}
                aria-describedby="key-error key-note"
              />
              <Button
                variant="ghost"
                size="icon"
                disabled={pending}
                onClick={() => setReveal(!reveal)}
                aria-label={reveal ? "Hide API key" : "Show API key"}
              >
                {reveal ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
              </Button>
            </div>
            <div id="key-error" role="alert">
              {message}
            </div>
            <Button type="submit" className="w-full h-12 mt-5" disabled={pending}>
              {pending ? (
                <>
                  Checking key
                  <LoaderCircle className="animate-spin" aria-hidden />
                </>
              ) : (
                <>
                  Sign in <ArrowRight aria-hidden />
                </>
              )}
            </Button>
            <p id="key-note">
              <ShieldCheck size={17} aria-hidden />
              Your key stays in memory until you refresh or sign out.
            </p>
          </form>
          <details>
            <summary>
              Where do I get an API key?
              <ChevronDown size={16} aria-hidden />
            </summary>
            <p>
              Ask your workspace administrator for a TrustRAG application key. Keep your model
              provider keys private.
            </p>
          </details>
        </div>
      </div>
    </main>
  )
}
