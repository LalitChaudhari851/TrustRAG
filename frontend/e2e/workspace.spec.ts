import { test, expect, type Page } from "@playwright/test"
import { menu, mockApi, signIn } from "./fixtures"

async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
}
test.beforeEach(async ({ page }) => {
  await mockApi(page)
  await page.emulateMedia({ colorScheme: "light" })
})

test("protected entry, rejected credentials, reset and key isolation", async ({ page }) => {
  await page.goto("/chat/one")
  await expect(page).toHaveURL(/\/connect$/)
  const field = page.locator("#key")
  await expect(field).toBeFocused()
  await expect(field).toHaveAttribute("type", "password")
  await signIn(page, "nope")
  await expect(page.getByRole("alert")).toContainText("rejected")
  await expect(field).toHaveValue("")
  await expect(field).toBeFocused()
  await signIn(page, "denied")
  await expect(page.getByRole("alert")).toContainText("no workspace")
  await signIn(page)
  await expect(page.getByRole("button", { name: "API ready" })).toBeVisible()
  await page.getByLabel("Draft a question").fill("private draft")
  await menu(page)
  await expect(page.getByText("Compare indexing methods")).toBeVisible()
  expect(
    await page.evaluate(() =>
      JSON.stringify([localStorage, sessionStorage, history.state, location.href, document.cookie]),
    ),
  ).not.toMatch(/demo|private draft|indexing methods/)
  await page.getByRole("button", { name: "Sign out" }).click()
  await signIn(page, "other")
  await expect(page.getByLabel("Draft a question")).toHaveValue("")
  await menu(page)
  await expect(page.getByText("No conversations yet.")).toBeVisible()
  await expect(page.getByText("Compare indexing methods")).toHaveCount(0)
  await page.reload()
  await expect(page).toHaveURL(/\/connect$/)
  await expect(field).toHaveValue("")
})
test("navigation, evidence, keyboard focus and appearance", async ({ page }, info) => {
  const screenshot = async (name: string) => {
    await fits(page)
    await page.evaluate(() => document.fonts.ready)
    if (process.env.TRUSTRAG_SCREENSHOTS === "1")
      await page.screenshot({
        path: "../scratch/phase2-" + info.project.name + "-" + name + ".png",
        animations: "disabled",
      })
  }
  await page.goto("/")
  await expect(page.locator("#key")).toBeFocused()
  expect(await page.locator("#key").evaluate((el) => getComputedStyle(el).outlineStyle)).toBe(
    "none",
  )
  expect(
    await page.locator(".credential").evaluate((el) => getComputedStyle(el).outlineStyle),
  ).toBe("solid")
  await screenshot("login")
  await page.getByRole("button", { name: "Dark" }).click()
  await screenshot("login-dark")
  await page.getByRole("button", { name: "Light" }).click()
  await signIn(page)
  await expect(page.locator("#main")).toBeFocused()
  await expect(page.getByRole("button", { name: "API ready" })).toBeVisible()
  await screenshot("light")
  const settings = page.getByRole("button", { name: "Appearance" })
  await settings.focus()
  await page.keyboard.press("Enter")
  await page.locator("label.mode").filter({ hasText: "Dark" }).click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await page.keyboard.press("Escape")
  await expect(settings).toBeFocused()
  const trigger = page.getByRole("button", { name: "Evidence", exact: true })
  await trigger.focus()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("heading", { name: "Evidence" })).toBeVisible()
  await screenshot("evidence")
  await page.keyboard.press("Escape")
  await expect(trigger).toBeFocused()
  await screenshot("dark")
  await menu(page)
  await screenshot("menu")
  const filter = page.getByRole("searchbox")
  await filter.fill("policy")
  await expect(page.getByText("Compare indexing methods")).toHaveCount(0)
  await page.getByRole("link", { name: "Document retention policy" }).click()
  await expect(page.locator("#main")).toBeFocused()
  await expect(page.getByRole("heading", { name: "Document retention policy" })).toBeVisible()
  await menu(page)
  await page.getByRole("link", { name: "New chat" }).click()
  await expect(page.getByLabel("Draft a question")).toBeVisible()
})
test("retry after outage, then clear a revoked key", async ({ page }) => {
  await page.goto("/chat")
  await page.route(
    "**/api/v1/threads",
    (route) => route.fulfill({ status: 503, json: { detail: "sensitive diagnostic" } }),
    { times: 1 },
  )
  await signIn(page)
  await menu(page)
  await expect(page.getByRole("alert")).toContainText("unavailable")
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByText("Compare indexing methods")).toBeVisible()
  await page.route("**/api/v1/threads", (route) => route.fulfill({ status: 401 }))
  await page.getByRole("button", { name: "Refresh conversations" }).click()
  await expect(page.getByRole("alert")).toContainText("no longer accepted")
  await expect(page.getByText("Compare indexing methods")).toHaveCount(0)
})
