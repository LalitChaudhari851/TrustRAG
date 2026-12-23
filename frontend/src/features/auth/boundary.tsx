import { useCallback, useEffect, useRef, useState } from "react"
import { Navigate, Outlet, useLocation } from "react-router-dom"
import { useQueryClient } from "@tanstack/react-query"
import { createAccess, type Access } from "@/api/access"
import { useTheme } from "@/features/appearance/theme"
import { AuthContext, useAuth, type Connection } from "./context"

export function Boundary() {
  useTheme()
  const client = useQueryClient()
  const access = useRef<Access | null>(null)
  const [connection, setConnection] = useState<Connection | null>(null)
  const [notice, setNotice] = useState("")
  const clear = useCallback(() => {
    access.current?.close()
    access.current = null
    client.clear()
  }, [client])
  const reset = useCallback(
    (message = "") => {
      clear()
      setConnection(null)
      setNotice(message)
    },
    [clear],
  )
  useEffect(() => {
    const leave = () => reset()
    window.addEventListener("pagehide", leave)
    return () => {
      window.removeEventListener("pagehide", leave)
      clear()
    }
  }, [clear, reset])
  async function signIn(key: string) {
    reset()
    const candidate = createAccess((message) => {
      if (access.current === candidate) reset(message)
    })
    access.current = candidate
    try {
      const canManageDocuments = await candidate.validate(key)
      if (access.current === candidate)
        setConnection({
          generation: crypto.randomUUID(),
          canManageDocuments,
          documents: candidate.documents,
          upload: candidate.upload,
          deleteDocument: candidate.deleteDocument,
          threads: candidate.threads,
          stream: candidate.stream,
          history: candidate.history,
          remove: candidate.remove,
          feedback: candidate.feedback,
        })
    } catch (error) {
      if (access.current === candidate) {
        clear()
        throw error
      }
    }
  }
  return (
    <AuthContext.Provider value={{ connection, notice, signIn, signOut: () => reset() }}>
      <Outlet />
    </AuthContext.Provider>
  )
}
export function Protected() {
  const { connection } = useAuth()
  const { pathname } = useLocation()
  return connection ? (
    <Outlet key={connection.generation} />
  ) : (
    <Navigate
      replace
      to="/connect"
      state={{
        from: ["/appearance", "/components", "/documents", "/evaluations"].includes(pathname)
          ? pathname
          : "/chat",
      }}
    />
  )
}
