import { useState } from "react"
import { RotateCcw, Eye } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Choice } from "@/components/ui/choice"
import { ModePicker } from "./mode-picker"
import { defaults, sizes, spacings, useAppearance } from "./preferences"

function ReadingPreview() {
  const numbers = useAppearance((state) => state.values.numbers)
  return (
    <section aria-label="Reading preview" className="reading-card">
      <header>
        <Eye size={16} aria-hidden />
        Live preview
      </header>
      <article className="reading">
        <h3>Hybrid retrieval</h3>
        <p>
          TrustRAG combines semantic search with keyword matching to find relevant passages across
          documents.
        </p>
        <pre aria-label="Example retrieval configuration" className={numbers ? "numbered" : ""}>
          <code>
            <span>{"{"}</span>
            <span>
              {"  "}
              <em>"retrieval_mode"</em>: <strong>"tinybert"</strong>
            </span>
            <span>{"}"}</span>
          </code>
        </pre>
      </article>
    </section>
  )
}

export function Appearance() {
  const { values, update } = useAppearance()
  const [message, setMessage] = useState("")
  return (
    <div onChangeCapture={() => setMessage("")}>
      <div className="page-title">
        <div>
          <h1>Appearance</h1>
          <p>Customize how TrustRAG looks on this device.</p>
        </div>
        <Button
          variant="outline"
          className="reset"
          aria-label="Reset to defaults"
          onClick={() => {
            update(defaults)
            setMessage("Appearance reset to defaults.")
          }}
        >
          <RotateCcw aria-hidden />
          <span>Reset to defaults</span>
        </Button>
        <span role="status" className="sr-only">
          {message}
        </span>
      </div>
      <ModePicker />
      <div className="reading-section">
        <section aria-labelledby="reading-heading">
          <h2 id="reading-heading" className="section-title">
            Reading preferences
          </h2>
          <div className="preference">
            <div>Text size</div>
            <Choice
              label="Text size"
              options={sizes}
              value={values.size}
              onChange={(size) => update({ size })}
            />
          </div>
          <div className="preference">
            <div>Line spacing</div>
            <Choice
              label="Line spacing"
              options={spacings}
              value={values.spacing}
              onChange={(spacing) => update({ spacing })}
            />
          </div>
          <label className="preference inline-setting">
            <span>Code line numbers</span>
            <Switch
              checked={values.numbers}
              onChange={(event) => update({ numbers: event.currentTarget.checked })}
            />
          </label>
        </section>
        <ReadingPreview />
      </div>
    </div>
  )
}
