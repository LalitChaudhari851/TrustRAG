import { test, expect } from "@playwright/test"
import { mockApi, menu, signIn } from "./fixtures"

test("historical charts, table and reviewed failures use the selected dataset", async ({
  page,
}, info) => {
  await mockApi(page)
  await page.emulateMedia({ colorScheme: "light" })
  await page.goto("/")
  await signIn(page)
  await menu(page)
  await page.getByRole("link", { name: "Evaluations" }).click()
  await expect(page.getByText("Historical", { exact: true })).toBeVisible()
  await expect(page.getByText("64 tasks · 55 answerable")).toBeVisible()
  await expect(page.getByText("14 Dec 2026")).toBeVisible()
  await expect(page.locator(".plot svg.recharts-surface")).toHaveCount(2)
  await expect(page.locator(".plot").first()).toContainText("98.18%")
  await expect(page.locator(".plot").last()).toContainText("3.067 s")
  const cases = page.getByRole("table", { name: "Reviewed cases" })
  await expect(cases.getByRole("row")).toHaveCount(6)
  await expect(cases).toContainText("t25")
  await expect(cases).toContainText("t61")
  await page.evaluate(() => document.fonts.ready)
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme })
    await expect
      .poll(() => page.locator("html").evaluate((el) => el.classList.contains("dark")))
      .toBe(colorScheme === "dark")
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (process.env.TRUSTRAG_SCREENSHOTS === "1")
      await page.screenshot({
        path: "../scratch/p5-" + info.project.name + "-" + colorScheme + ".png",
        fullPage: true,
        animations: "disabled",
      })
  }
  await page.getByRole("button", { name: "Table", exact: true }).click()
  const table = page.getByRole("table", { name: "Baseline and candidate measurements" })
  await expect(table.getByText("69/70")).toBeVisible()
  await expect(table.getByText("79/79")).toBeVisible()
  await expect(table.getByText("52/55")).toHaveCount(2)
  await expect(table.getByText("93.75%")).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole("button", { name: "Baseline", exact: true }).click()
  await expect(cases.getByRole("row")).toHaveCount(13)
  await page.getByRole("combobox", { name: "Dataset" }).selectOption("lab")
  await expect(table.getByText("96.15%").first()).toBeVisible()
  await expect(page.getByText("30 tasks · 26 answerable")).toBeVisible()
  await expect(cases).not.toContainText("t25")
  await page.getByRole("button", { name: "Sign out" }).click()
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible()
})

test("protected dashboard handles loading, error, retry and empty archive", async ({ page }) => {
  let requests = 0
  await mockApi(page)
  let finish!: () => void
  const gate = new Promise<void>((resolve) => {
    finish = resolve
  })
  await page.route("**/evaluations.json", async (route) => {
    requests++
    expect(route.request().headers()["x-api-key"]).toBeUndefined()
    await gate
    return route.fulfill(requests === 1 ? { status: 503, body: "private message" } : { json: [] })
  })
  await page.goto("/evaluations")
  await expect(page.locator("#key")).toBeVisible()
  expect(requests).toBe(0)
  await signIn(page)
  await expect(page.getByText("Loading benchmark results…")).toBeVisible()
  finish()
  await expect(page.getByRole("alert")).toContainText("Could not load")
  await expect(page.getByRole("alert")).not.toContainText("private message")
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByText("No historical evaluations are available.")).toBeVisible()
})
