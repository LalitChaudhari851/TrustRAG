import { Moon, Sun, Monitor } from "lucide-react"
import { useAppearance } from "@/features/appearance/preferences"

export function Brand() {
  return (
    <span className="brand">
      <img width="34" height="34" src="/mark.svg" alt="" />
      TrustRAG
    </span>
  )
}
export function ThemeControl() {
  const { values, update } = useAppearance()
  return (
    <div className="theme-control" role="group" aria-label="Color mode">
      {(
        [
          ["Light", Sun],
          ["Dark", Moon],
          ["System", Monitor],
        ] as const
      ).map(([label, Icon]) => (
        <button
          type="button"
          key={label}
          title={label}
          aria-label={label}
          aria-pressed={values.mode === label}
          onClick={() => update({ mode: label })}
        >
          <Icon aria-hidden size={17} />
        </button>
      ))}
    </div>
  )
}
