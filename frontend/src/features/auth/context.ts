import { createContext, useContext } from "react"
import type { Access } from "@/api/access"

export type Connection = {
  canManageDocuments: boolean
  documents: Access["documents"]
  upload: Access["upload"]
  deleteDocument: Access["deleteDocument"]
  generation: string
  threads: Access["threads"]
  stream: Access["stream"]
  history: Access["history"]
  remove: Access["remove"]
  feedback: Access["feedback"]
}
type Auth = {
  connection: Connection | null
  notice: string
  signIn: (key: string) => Promise<void>
  signOut: () => void
}
export const AuthContext = createContext<Auth | null>(null)
export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error("Missing authentication boundary")
  return auth
}
