import { LogOut } from "lucide-react"
import { Link } from "react-router-dom"
import { useAuth } from "@/features/auth/context"
import { Brand, ThemeControl } from "./identity"
import { Button } from "./ui/button"

export function WorkspaceHeader() {
  const { signOut } = useAuth()
  return (
    <header className="border-b border-border">
      <div className="mx-auto flex h-16 max-w-[1060px] items-center gap-3 px-4 sm:px-8">
        <Link to="/chat" className="mr-auto">
          <Brand />
        </Link>
        <ThemeControl />
        <Button variant="ghost" size="icon" aria-label="Sign out" onClick={signOut}>
          <LogOut aria-hidden />
        </Button>
      </div>
    </header>
  )
}
