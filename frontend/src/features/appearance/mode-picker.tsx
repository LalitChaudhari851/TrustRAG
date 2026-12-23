import { Monitor, Sun, Moon, Check } from "lucide-react"
import { useAppearance } from "./preferences"

const modes = [
  ["Light", Sun],
  ["Dark", Moon],
  ["System", Monitor],
] as const

// The miniature is drawn entirely with the two sets of surface tokens.
function Miniature({ dark = false }: { dark?: boolean }) {
  return (
    <span aria-hidden="true" className={dark ? "mini night" : "mini"}>
      <span className="mini-frame">
        <span className="mini-nav">
          <b />
          <i />
          <i />
          <i />
          <i />
        </span>
        <span className="mini-page">
          <span className="mini-query" />
          <span className="mini-answer">
            <b />
            <span>
              <i />
              <i />
              <i />
            </span>
          </span>
          <span className="mini-compose">
            <span />
            <b />
          </span>
        </span>
      </span>
    </span>
  )
}
export function ModePicker() {
  const { values, update } = useAppearance()
  return (
    <fieldset>
      <legend className="section-title mb-4">Color mode</legend>
      <div className="modes">
        {modes.map(([name, Icon]) => (
          <label className="mode" key={name}>
            <input
              type="radio"
              name="color-mode"
              className="sr-only"
              checked={values.mode === name}
              onChange={() => update({ mode: name })}
            />
            <span className="mode-pic">
              {name !== "Dark" && <Miniature />}
              {name !== "Light" && <Miniature dark />}
            </span>
            <span className="mode-label">
              <Icon size={17} aria-hidden />
              {name}
              <span className="indicator">
                <Check size={12} strokeWidth={3} aria-hidden />
              </span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
