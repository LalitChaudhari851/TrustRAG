import { useLayoutEffect } from "react"
import { useAppearance } from "./preferences"

export function useTheme() {
  const { mode, size, spacing } = useAppearance((state) => state.values)
  useLayoutEffect(() => {
    const system = window.matchMedia("(prefers-color-scheme: dark)")
    const root = document.documentElement
    const apply = () => {
      const dark = mode === "Dark" || (mode === "System" && system.matches)
      root.classList.toggle("dark", dark)
    }
    root.dataset.size = size
    root.dataset.spacing = spacing
    apply()
    if (mode !== "System") return
    system.addEventListener("change", apply)
    return () => system.removeEventListener("change", apply)
  }, [mode, size, spacing])
}
