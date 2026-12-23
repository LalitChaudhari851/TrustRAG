import { type Page, expect } from "@playwright/test"
export const config = { GUARD_MODE: "single_call", RETRIEVAL_MODE: "rrf", model_warnings: [] }
export const sample = [
  { id: "one", title: "Compare indexing methods" },
  { id: "two", title: "Document retention policy" },
  { id: "three", title: "API configuration guide" },
].map((item) => ({
  ...item,
  updated_at: new Date().toISOString(),
  created_at: new Date().toISOString(),
}))
export async function mockApi(page: Page) {
  await page.route("**/api/config", (route) => {
    const key = route.request().headers()["x-api-key"]
    return route.fulfill(
      key === "demo" || key === "other"
        ? { json: config }
        : { status: key === "denied" ? 403 : 401, json: { detail: "sensitive diagnostic" } },
    )
  })
  await page.route("**/api/ready", (route) => route.fulfill({ json: { status: "ready" } }))
  await page.route("**/api/v1/threads/*", (route) => {
    const item = sample.find((t) =>
      route
        .request()
        .url()
        .endsWith("/" + t.id),
    )
    return route.fulfill(
      item && route.request().headers()["x-api-key"] === "demo"
        ? { json: { ...item, messages: [] } }
        : { status: 404 },
    )
  })
  await page.route("**/api/v1/threads", (route) =>
    route.fulfill({ json: route.request().headers()["x-api-key"] === "demo" ? sample : [] }),
  )
}
export async function signIn(page: Page, key = "demo") {
  await page.getByLabel("API key", { exact: true }).fill(key)
  await page.getByRole("button", { name: "Sign in" }).click()
}
export async function menu(page: Page) {
  if (page.viewportSize()!.width < 900)
    await page.getByRole("button", { name: "Open conversations" }).click()
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible()
}
