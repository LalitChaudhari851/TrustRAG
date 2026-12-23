import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Settings2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Modal } from "@/components/ui/modal"
import { checkReadiness } from "@/api/access"
import { Appearance } from "@/features/appearance/appearance"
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
  const [panel, setPanel] = useState<"menu" | "settings" | "evidence" | null>(null)
  const close = () => {
    setPanel(null)
  }
  return (
    <div className="workspace">
      <a className="skip" href="#main">
        Skip to content
      </a>
      <div className="desk">
        <header className="workspace-bar">
          <strong>Workspace</strong>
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
        </header>
        <main tabIndex={-1} id="main" className="reading-area" />
      </div>
      {panel === "settings" && (
        <Modal label="Appearance" position="center" close={close}>
          <Appearance />
        </Modal>
      )}
    </div>
  )
}
