import { test, expect, type Page } from "@playwright/test"
import { mockApi, signIn } from "./fixtures"

const endpoint = "**/api/v1/chat/stream"
const headers = { "content-type": "text/event-stream", "x-thread-id": "thread-abc" }
const frame = (name: string, data: unknown) =>
  "event: " + name + "\ndata: " + JSON.stringify(data) + "\n\n"
async function send(page: Page) {
  const field = page.getByLabel("Draft a question")
  await field.fill("How do I configure the workspace?")
  await field.press("Enter")
}
async function capture(page: Page, project: string, name: string) {
  await page.evaluate(() => document.fonts.ready)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await expect(page.getByLabel("Draft a question")).toBeInViewport()
  if (process.env.TRUSTRAG_SCREENSHOTS === "1")
    await page.screenshot({
      path: "../scratch/p34-" + project + "-" + name + ".png",
      animations: "disabled",
    })
}
test.beforeEach(async ({ page }) => {
  await mockApi(page)
  await page.emulateMedia({ colorScheme: "light" })
  await page.goto("/")
  await signIn(page)
})

test("guard outage is distinct from refusal and never replays a turn", async ({ page }, info) => {
  let posts = 0
  await page.route(endpoint, (route) => {
    posts++
    return route.fulfill({
      headers,
      body: frame("error", {
        code: "guard_unavailable",
        message: "sensitive diagnostic",
        retryable: true,
      }),
    })
  })
  await page.route("**/api/v1/threads/thread-abc", (route) => route.fulfill({ status: 503 }))
  await send(page)
  await expect(page.getByRole("alert")).toContainText("Safety service unavailable")
  await expect(page.getByText("sensitive diagnostic")).toHaveCount(0)
  await capture(page, info.project.name, "outage")
  await page.getByRole("button", { name: "Check history" }).click()
  await expect(page.getByText(/Could not check saved messages/)).toBeVisible()
  await expect(page.getByRole("button", { name: "Send message" })).toBeDisabled()
  expect(posts).toBe(1)
})
test("partial response reconciles against saved history with no duplicate POST", async ({
  page,
}, info) => {
  let posts = 0,
    reads = 0
  await page.route(endpoint, (route) => {
    posts++
    return route.fulfill({
      headers,
      body: frame("token", { delta: "Open **Settings** to configure" }),
    })
  })
  await page.route("**/api/v1/threads/thread-abc", (route) => {
    reads++
    const user = {
      id: "q1",
      created_at: "t",
      content: "How do I configure the workspace?",
      role: "user",
      turn_status: reads === 1 ? "pending" : "completed",
    }
    const answer = {
      role: "assistant",
      content: "Open **Settings** to configure your workspace. [1]",
      reply_to: "q1",
      id: "a1",
      created_at: "t",
      sources: [{ source: "Guide.md", section: "Setup", snippet: "Settings", id: "doc-1" }],
    }
    return route.fulfill({
      json: {
        id: "thread-abc",
        title: "Settings",
        created_at: "t",
        updated_at: "t",
        messages: reads === 1 ? [user] : [user, answer],
      },
    })
  })
  await send(page)
  await expect(page.getByRole("alert")).toContainText("Connection interrupted")
  await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(0)
  await page.emulateMedia({ colorScheme: "dark" })
  await capture(page, info.project.name, "partial")
  const check = page.getByRole("button", { name: "Check history" })
  await check.click()
  await expect(page.getByText(/still has a pending turn/)).toBeVisible()
  await expect(page.getByRole("button", { name: "Send message" })).toBeDisabled()
  await check.click()
  await expect(page.getByRole("button", { name: "Open citation 1, Guide.md" })).toBeVisible()
  await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(1)
  await expect(page.getByRole("alert")).toHaveCount(0)
  await expect(page.getByLabel("Draft a question")).toBeFocused()
  await capture(page, info.project.name, "recovered")
  expect(posts).toBe(1)
  expect(reads).toBe(2)
})
test("HTTP throttling honors Retry-After without automatic resend", async ({ page }) => {
  let posts = 0
  await page.route(endpoint, (route) => {
    posts++
    return route.fulfill({ status: 429, headers: { "retry-after": "90" }, body: "server details" })
  })
  await send(page)
  await expect(page.getByRole("alert")).toContainText("Rate limit reached")
  await page.getByRole("button", { name: "Edit question" }).click()
  const field = page.getByLabel("Draft a question")
  await expect(field).toHaveValue("How do I configure the workspace?")
  await field.press("Enter")
  await expect(page.getByRole("button", { name: "Send message" })).toBeDisabled()
  await expect(page.getByText(/Send available in/)).toBeVisible()
  expect(posts).toBe(1)
})
test("insufficient evidence stays a completed outcome", async ({ page }, info) => {
  await page.route(endpoint, (route) =>
    route.fulfill({
      headers,
      body:
        frame("sources", []) +
        frame("token", { delta: "I cannot answer this question from the available evidence." }) +
        frame("done", { message_id: "a", outcome: "insufficient_evidence" }),
    }),
  )
  await send(page)
  await expect(page.getByText("Insufficient evidence")).toBeVisible()
  await expect(page.getByRole("button", { name: "Copy answer" })).toBeVisible()
  await expect(page.getByRole("alert")).toHaveCount(0)
  await capture(page, info.project.name, "evidence")
})
test("network failure before headers offers a read-only check", async ({ page }) => {
  let posts = 0
  await page.route(endpoint, (route) => {
    posts++
    return route.abort("failed")
  })
  await send(page)
  await expect(page.getByRole("alert")).toContainText("Connection interrupted")
  await page.getByRole("button", { name: "Check recent chats" }).click()
  await expect(page.getByRole("searchbox")).toBeVisible()
  expect(posts).toBe(1)
})
