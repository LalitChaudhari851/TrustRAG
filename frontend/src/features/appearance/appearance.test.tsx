import { render, screen, act } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, it, expect, vi } from "vitest"
import { createMemoryRouter, RouterProvider } from "react-router-dom"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { routes } from "@/routes"
import { Appearance } from "./appearance"
import { useTheme } from "./theme"
import { useAppearance, defaults, readPreferences } from "./preferences"

let media: EventTarget & { matches: boolean }
beforeEach(() => {
  localStorage.clear()
  useAppearance.getState().update(defaults)
  media = Object.assign(new EventTarget(), { matches: false })
  vi.stubGlobal("matchMedia", () => media)
  vi.stubGlobal("scrollTo", vi.fn())
})
function Preview() {
  useTheme()
  return <Appearance />
}
function mount() {
  render(<Preview />)
  return userEvent.setup()
}
it("follows the OS until the reader selects an explicit theme", async () => {
  const user = mount()
  expect(screen.getByRole("radio", { name: "System" })).toBeChecked()
  act(() => {
    media.matches = true
    media.dispatchEvent(new Event("change"))
  })
  expect(document.documentElement).toHaveClass("dark")
  await user.click(screen.getByRole("radio", { name: "Light" }))
  act(() => {
    media.dispatchEvent(new Event("change"))
  })
  expect(document.documentElement).not.toHaveClass("dark")
  expect(readPreferences().mode).toBe("Light")
})
it("updates the reading preview and resets all preferences", async () => {
  const user = mount()
  await user.click(screen.getByText("Large"))
  await user.click(screen.getByText("Compact"))
  await user.click(screen.getByRole("switch"))
  expect(document.documentElement.dataset.size).toBe("Large")
  expect(document.documentElement.dataset.spacing).toBe("Compact")
  expect(readPreferences().numbers).toBe(false)
  await user.click(screen.getByRole("button", { name: "Reset to defaults" }))
  expect(screen.getByRole("switch")).toBeChecked()
  expect(readPreferences()).toEqual(defaults)
})
it("rejects malformed persisted settings", () => {
  localStorage.setItem("trustrag.appearance.v1", "{")
  expect(readPreferences()).toEqual(defaults)
})
it("offers a safe fallback for unknown routes", async () => {
  const user = userEvent.setup()
  const router = createMemoryRouter(routes, { initialEntries: ["/missing"] })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  await user.click(screen.getByText("Back to workspace"))
  expect(await screen.findByRole("heading", { name: "Sign in to TrustRAG" })).toBeVisible()
})
