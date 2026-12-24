import { test, expect } from "@playwright/test"
import { mockApi, signIn, menu } from "./fixtures"
const endpoint = "**/api/v1/chat/stream"
const token = 'event: token\ndata: {"delta":"**Partial**"}\n\n'
const done = 'event: done\ndata: {"outcome":"generated","message_id":"a1"}\n\n'
const headers = { "content-type": "text/event-stream", "x-thread-id": "thread-123" }
test.beforeEach(async ({ page }) => {
  await mockApi(page)
  await page.goto("/")
  await signIn(page)
})
test("suggestions, multiline send, follow-up ID and new chat", async ({ page }) => {
  const calls: unknown[] = []
  await page.route(endpoint, async (route) => {
    expect(route.request().method()).toBe("POST")
    expect(route.request().headers()["x-api-key"]).toBe("demo")
    calls.push(route.request().postDataJSON())
    await route.fulfill({ headers, body: token + done })
  })
  const field = page.getByLabel("Draft a question")
  await page.getByText("What requirements are documented?").click()
  await expect(field).toBeFocused()
  await field.press("Shift+Enter")
  await field.pressSequentially("Explain.")
  expect(calls).toHaveLength(0)
  await field.press("Enter")
  await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(1)
  await expect(page.locator("strong").filter({ hasText: "Partial" })).toBeVisible()
  await expect(page).toHaveURL(/chat\/thread-123$/)
  await expect(field).toBeFocused()
  await field.fill("More")
  await page.getByRole("button", { name: "Send message" }).click()
  await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(2)
  expect(calls).toEqual([
    { q: "What requirements are documented?\nExplain." },
    { q: "More", thread_id: "thread-123" },
  ])
  await menu(page)
  await page.getByRole("link", { name: "New chat" }).click()
  await expect(page.getByText("What requirements are documented?")).toBeVisible()
  await expect(page.getByText("Partial")).toHaveCount(0)
})
test("EOF without done never completes a turn", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ headers, body: token }))
  const field = page.getByLabel("Draft a question")
  await field.fill("Test")
  await field.press("Enter")
  await expect(page.getByRole("alert")).toContainText("Incomplete response")
  await expect(page.getByText("Partial")).toBeVisible()
  await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(0)
  await expect(page.getByRole("button", { name: "Stop", exact: true })).toHaveCount(0)
})
test("unauthorized chat resets access and clears private messages", async ({ page }) => {
  await page.route(endpoint, (route) => route.fulfill({ status: 401 }))
  const field = page.getByLabel("Draft a question")
  await field.fill("Private message")
  await field.press("Enter")
  await expect(page).toHaveURL(/connect$/)
  await expect(page.getByText("Private message")).toHaveCount(0)
})
test("a long answer scrolls within the reading area and lets the reader return to the end", async ({
  page,
}) => {
  const body =
    "event: token\ndata: " +
    JSON.stringify({ delta: "A line of text.\n\n".repeat(100) }) +
    "\n\n" +
    done
  await page.route(endpoint, (route) => route.fulfill({ headers, body }))
  const field = page.getByLabel("Draft a question")
  await field.fill("Long answer")
  await field.press("Enter")
  const scroll = page.getByRole("region", { name: "Messages" })
  const bottom = () => scroll.evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight)
  await expect(page.getByRole("button", { name: "Copy answer" })).toBeInViewport()
  await expect.poll(bottom).toBeLessThan(2)
  await scroll.evaluate((el) => {
    el.scrollTop = 0
  })
  await page.getByRole("button", { name: "Jump to latest" }).click()
  await expect.poll(bottom).toBeLessThan(2)
  await expect(field).toBeInViewport()
})
