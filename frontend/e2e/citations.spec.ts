import { test, expect } from "@playwright/test"
import { mockApi, signIn, menu } from "./fixtures"
function frame(event: string, data: unknown) {
  return "event: " + event + "\ndata: " + JSON.stringify(data) + "\n\n"
}
test("answer-scoped citations, evidence navigation, disclosure and focus", async ({
  page,
}, info) => {
  await mockApi(page)
  let turn = 0
  const unexpected: string[] = []
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname
    if (
      path.startsWith("/api/") &&
      !["/api/config", "/api/ready", "/api/v1/threads", "/api/v1/chat/stream"].includes(path)
    )
      unexpected.push(path)
  })
  await page.route("**/api/v1/chat/stream", (route) => {
    const request = route.request()
    expect(request.headers()["x-eval-trace"]).toBeUndefined()
    expect(request.postDataJSON()).not.toHaveProperty("return_trace")
    turn++
    const cards = [
      {
        id: "doc-1",
        source: "Manual.pdf",
        section: "Setup",
        page: 3,
        snippet: "Use the installer.",
      },
      {
        id: "id-42",
        score: 0.91354,
        rerank_score: 0.99875,
        source: turn === 1 ? "Guide.md" : "Notes.md",
        section: "Configuration",
        page: null,
        snippet:
          turn === 1 ? "Keep settings in the workspace." : "Start with the default settings.",
      },
    ]
    return route.fulfill({
      headers: { "content-type": "text/event-stream", "x-thread-id": "thread-100" },
      body:
        frame("sources", cards) +
        frame("trace", { content: "restricted private text", chunk_index: 42 }) +
        frame("token", { delta: "Use the defaults [2]. Invalid [9]." }) +
        frame("done", {
          message_id: "a" + turn,
          outcome: "generated",
          ...(turn === 1
            ? { retrieval_mode: "tinybert", latency_ms: 1234, time_to_first_token_ms: 150 }
            : {}),
          cited_source_ids: ["id-42"],
          invalid_citation_numbers: [9],
        }),
    })
  })
  await page.goto("/")
  await signIn(page)
  const input = page.getByLabel("Draft a question")
  for (const q of ["Where do settings go?", "What are the defaults?"]) {
    await input.fill(q)
    await input.press("Enter")
    await expect(
      page.getByRole("button", {
        name: q.startsWith("Where") ? "Open citation 2, Guide.md" : "Open citation 2, Notes.md",
      }),
    ).toBeVisible()
  }
  const chip = page.getByRole("button", { name: "Open citation 2, Guide.md" })
  await chip.focus()
  await page.keyboard.press("Enter")
  const panel = page.getByRole("complementary", { name: "Source evidence" })
  await expect(panel.getByRole("article")).toBeFocused()
  await expect(panel.getByRole("article")).toContainText("Keep settings in the workspace.")
  await expect(panel.getByRole("article")).not.toContainText("Page")
  await expect(panel).not.toContainText("Notes.md")
  await expect(panel).not.toContainText("restricted private text")
  await expect(panel).not.toContainText("Chunk")
  await expect(panel.getByText("id-42")).toBeVisible()
  const summary = panel.getByText("Retrieval insights")
  await summary.focus()
  await page.keyboard.press("Enter")
  await expect(panel).toContainText("2 of 2")
  await expect(panel).toContainText("TinyBERT")
  await expect(panel).toContainText("1,234 ms")
  await expect(panel).toContainText("150 ms")
  await expect(panel.getByText("Unavailable", { exact: true })).toHaveCount(2)
  await expect(panel).not.toContainText(/0\.91354|0\.99875|restricted private text/)
  if (process.env.TRUSTRAG_SCREENSHOTS === "1") {
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({
      path: "../scratch/p5-insights-" + info.project.name + ".png",
      animations: "disabled",
    })
  }
  if (info.project.name !== "desktop")
    await expect(page.getByRole("dialog", { name: "Evidence" })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await panel.getByRole("button", { name: /Manual.pdf/ }).click()
  await expect(panel.getByRole("article")).toHaveText(/Setup · Page 3/)
  await expect(panel).toContainText("1 of 2")
  await expect(panel.getByRole("article")).toBeFocused()
  await page.keyboard.press("Escape")
  await expect(chip).toBeFocused()
  const next = page.getByRole("button", { name: "Open citation 2, Notes.md" })
  await next.click()
  await expect(panel.getByRole("article")).toContainText("Start with the default settings.")
  await summary.click()
  await expect(panel.getByText("Unavailable", { exact: true })).toHaveCount(5)
  await expect(panel).not.toContainText("1,234 ms")
  await panel.getByRole("button", { name: "Back to answer" }).click()
  await expect(next).toBeFocused()
  await expect(page.getByTitle("Citation unavailable")).toHaveCount(2)
  await menu(page)
  await page.getByRole("link", { name: "New chat" }).click()
  await page.getByRole("button", { name: "Evidence", exact: true }).click()
  await expect(panel).toContainText("No answer selected")
  expect(unexpected).toEqual([])
})
