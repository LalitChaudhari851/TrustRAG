import { test, expect, type Page } from "@playwright/test"
import { mockApi, signIn, menu, sample } from "./fixtures"
const old = {
  ...sample[0],
  messages: [
    {
      id: "user-one",
      role: "user",
      content: "Previous question",
      created_at: "t",
      turn_status: "completed",
    },
    {
      id: "saved-answer",
      role: "assistant",
      content: "Previous answer [1]",
      reply_to: "user-one",
      created_at: "t",
      sources: [
        { id: "passage", section: "Guide", source: "Index.md", snippet: "Earlier source." },
      ],
    },
  ],
}
async function open(page: Page, name: string) {
  await menu(page)
  await page.getByRole("link", { name }).click()
}
test.beforeEach(async ({ page }) => {
  await mockApi(page)
  await page.goto("/")
  await signIn(page)
})
test("restores citations, sends owner-scoped feedback and confirms deletion", async ({ page }) => {
  let deleted = false
  let rating: unknown
  await page.route("**/api/v1/threads", (route) =>
    route.fulfill({ json: deleted ? sample.slice(1) : sample }),
  )
  await page.route("**/api/v1/threads/one", (route) => {
    if (route.request().method() === "DELETE") deleted = true
    return route.fulfill({ json: deleted ? { status: "ok" } : old })
  })
  await page.route("**/api/v1/feedback", (route) => {
    expect(route.request().headers()["x-api-key"]).toBe("demo")
    rating = route.request().postDataJSON()
    return route.fulfill({ json: { status: "ok", feedback_id: "feedback-one" } })
  })
  await open(page, "Compare indexing methods")
  await page.getByRole("button", { name: "Open citation 1, Index.md" }).click()
  await expect(page.getByText("Earlier source.")).toBeVisible()
  await page.keyboard.press("Escape")
  await page.getByRole("button", { name: "Not helpful" }).click()
  await page.getByLabel("Comment (optional)").fill("More detail")
  await page.getByRole("button", { name: "Send feedback" }).click()
  await expect(page.getByText("Feedback sent")).toBeVisible()
  expect(rating).toEqual({ message_id: "saved-answer", rating: "down", comment: "More detail" })
  await menu(page)
  const remove = page.getByRole("button", { name: "Delete Compare indexing methods" })
  await remove.click()
  await page.getByRole("button", { name: "Cancel" }).click()
  expect(deleted).toBe(false)
  await remove.click()
  await page.getByRole("button", { name: "Delete conversation", exact: true }).click()
  await expect(page).toHaveURL(/\/chat$/)
  await expect(page.getByText("Previous question")).toHaveCount(0)
  await menu(page)
  await expect(page.getByRole("link", { name: "Compare indexing methods" })).toHaveCount(0)
  expect(deleted).toBe(true)
})
test("late history cannot cross conversations or sign-out", async ({ page }) => {
  let release!: () => void
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route("**/api/v1/threads/one", async (route) => {
    await gate
    await route.fulfill({ json: old })
  })
  await open(page, "Compare indexing methods")
  await expect(page.getByText("Loading conversation…")).toBeVisible()
  await open(page, "Document retention policy")
  await expect(page.getByLabel("Draft a question")).toBeVisible()
  expect(await page.getByText("Previous question").count()).toBe(0)
  await open(page, "Compare indexing methods")
  await expect(page.getByText("Loading conversation…")).toBeVisible()
  await menu(page)
  await page.getByRole("button", { name: "Sign out" }).click()
  await signIn(page, "other")
  release()
  await menu(page)
  await expect(page.getByText("No conversations yet.")).toBeVisible()
  await expect(page.getByText("Previous question")).toHaveCount(0)
})
test("switching from a pending send cannot append to the next thread", async ({ page }) => {
  let release!: () => void
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  const sent: unknown[] = []
  await page.route("**/api/v1/chat/stream", async (route) => {
    const request = route.request().postDataJSON()
    sent.push(request)
    if (request.thread_id === "one") await gate
    const text = request.thread_id === "one" ? "Late result" : "Current result"
    await route.fulfill({
      contentType: "text/event-stream",
      body:
        "event: token\ndata: " +
        JSON.stringify({ delta: text }) +
        '\n\nevent: done\ndata: {"message_id":"m","outcome":"generated"}\n\n',
    })
  })
  async function sendInThread(name: string, question: string) {
    await open(page, name)
    // The URL changes before React replaces the previous thread's composer.
    await expect(page.getByRole("heading", { level: 1, name, exact: true })).toBeVisible()
    const field = page.getByLabel("Draft a question")
    await field.fill(question)
    await field.press("Enter")
  }
  try {
    await sendInThread("Compare indexing methods", "First")
    await expect.poll(() => sent).toEqual([{ q: "First", thread_id: "one" }])
    await expect(page.getByRole("button", { name: "Stop", exact: true })).toBeVisible()
    await sendInThread("Document retention policy", "Second")
    await expect.poll(() => sent).toHaveLength(2)
  } finally {
    release()
  }
  await expect(page.getByText("Current result")).toBeVisible()
  await expect(page.getByText("Late result")).toHaveCount(0)
  expect(sent).toEqual([
    { q: "First", thread_id: "one" },
    { q: "Second", thread_id: "two" },
  ])
})
