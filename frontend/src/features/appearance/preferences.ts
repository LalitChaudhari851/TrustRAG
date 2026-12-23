import { create } from "zustand"
import { z } from "zod"

export const sizes = ["Small", "Default", "Large"] as const
export const spacings = ["Compact", "Default", "Relaxed"] as const
export const preferences = z.object({
  mode: z.enum(["Light", "Dark", "System"]),
  size: z.enum(sizes),
  spacing: z.enum(spacings),
  numbers: z.boolean(),
})
export type Preferences = z.infer<typeof preferences>
export const defaults: Preferences = {
  mode: "System",
  size: "Default",
  spacing: "Default",
  numbers: true,
}
const key = "trustrag.appearance.v1"
export function readPreferences(): Preferences {
  try {
    const parsed = preferences.safeParse(JSON.parse(localStorage.getItem(key) ?? "null"))
    if (parsed.success) return parsed.data
  } catch {
    /* Storage can be disabled by browser policy. */
  }
  return defaults
}
type AppearanceState = { values: Preferences; update: (change: Partial<Preferences>) => void }
export const useAppearance = create<AppearanceState>((set) => ({
  values: readPreferences(),
  update: (change) => set((state) => ({ values: { ...state.values, ...change } })),
}))
useAppearance.subscribe(({ values }) => {
  try {
    localStorage.setItem(key, JSON.stringify(preferences.parse(values)))
  } catch {
    /* Keep in-memory preferences available. */
  }
})
