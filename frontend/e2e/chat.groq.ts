import { spawn } from "node:child_process"
import { randomUUID } from "node:crypto"
import { once } from "node:events"
import { expect, test } from "@playwright/test"
import { signIn } from "./fixtures"

test("fictional Groq conversation streams, cites, persists and accepts feedback", async ({
  page,
  request,
}) => {
  test.setTimeout(360000)
  const port = process.env.TRUSTRAG_LOCAL_PORT
  if (process.env.TRUSTRAG_LIVE_GROQ !== "1" || port !== "18087")
    throw new Error("Use the opt-in Groq configuration.")
  const key = randomUUID()
  const api = spawn(process.env.TRUSTRAG_TEST_PYTHON || "python", ["scripts/groq_smoke.py", port], {
    stdio: ["pipe", "inherit", "inherit"],
  })
  const stopped = once(api, "exit")
  api.stdin.write(key + "\n")
  try {
    await expect
      .poll(
        async () => {
          if (api.exitCode !== null) throw new Error("Groq test API exited before it was ready.")
          return (await request.get("/api/config")).status()
        },
        { timeout: 180000, intervals: [2000, 5000] },
      )
      .toBe(401)
    await page.emulateMedia({ colorScheme: "light" })
    await page.goto("/")
    await signIn(page, key)
    await expect(page.getByRole("button", { name: "API ready" })).toBeVisible()
    // Chrome may discard SSE bodies before Playwright can read them. Observe a
    // clone in the browser and return the original stream immediately to React.
    const streams = await page.evaluateHandle(() => {
      const observed: Promise<string[]>[] = []
      const fetch = window.fetch.bind(window)
      window.fetch = async (...args) => {
        const result = await fetch(...args)
        if (result.headers.get("content-type")?.startsWith("text/event-stream")) {
          observed.push(
            result
              .clone()
              .text()
              .then((data) => Array.from(data.matchAll(/^event: (\w+)/gm), (match) => match[1]!)),
          )
        }
        return result
      }
      return observed
    })
    const input = page.getByLabel("Draft a question")
    const citation = page.getByRole("button", {
      name: /^Open citation \d+, Kestrel operations\.md/,
    })
    let thread = ""
    async function ask(question: string, fact: RegExp) {
      const stream = page.waitForResponse("**/api/v1/chat/stream", { timeout: 90000 })
      await input.fill(question)
      await input.press("Enter")
      const response = await stream
      expect(response.status()).toBe(200)
      expect(response.headers()["content-type"]).toContain("text/event-stream")
      expect(response.request().postDataJSON().thread_id).toBe(thread || undefined)
      thread ||= response.headers()["x-thread-id"] ?? ""
      expect(thread).toBeTruthy()
      await expect.poll(() => streams.evaluate((queue) => queue.length)).toBe(1)
      const events = await streams.evaluate((queue) => queue.shift()!)
      const tokens = events.filter((event) => event === "token").length
      console.log("SSE token events", tokens, "terminal event", events.at(-1))
      expect(events.at(-1)).toBe("done")
      expect(events).toContain("sources")
      expect(tokens).toBeGreaterThan(1)
      const last = page.locator(".exchange").last()
      await expect(last.locator(".answer")).toContainText(fact)
      await expect(last.getByRole("button", { name: /^Open citation/ }).first()).toBeVisible()
    }
    async function capture(name: string) {
      await page.evaluate(() => document.fonts.ready)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true,
      )
      if (process.env.TRUSTRAG_SCREENSHOTS === "1")
        await page.screenshot({ path: "../scratch/p35-" + name + ".png", animations: "disabled" })
    }
    await ask("How long does Kestrel keep backups and where are they stored?", /45 days/i)
    await expect(page.locator(".answer").first()).toContainText(/Amber Vault/i)
    await ask("When does the Kestrel team test restores?", /Friday/i)
    await expect(page.locator(".exchange")).toHaveCount(2)
    await citation.last().click()
    const evidence = page.getByRole("complementary", { name: "Source evidence" })
    await expect(evidence.getByRole("article")).toContainText("every Friday")
    await capture("light")
    await page.emulateMedia({ colorScheme: "dark" })
    await expect(page.locator("html")).toHaveClass(/dark/)
    await capture("dark")
    await page.keyboard.press("Escape")
    await page.getByRole("button", { name: "Sign out" }).click()
    await signIn(page, key)
    await page.getByRole("link", { name: /^How long does Kestrel/ }).click()
    await expect(page).toHaveURL(new RegExp("/chat/" + thread + "$"))
    await expect(page.locator(".exchange")).toHaveCount(2)
    await expect(page.locator(".answer").first()).toContainText(/45 days/i)
    await expect(page.locator(".answer").last()).toContainText(/Friday/i)
    await page.getByRole("button", { name: "Helpful", exact: true }).last().click()
    await page.getByLabel("Comment (optional)").fill("Confirmed with the Kestrel policy.")
    await page.getByRole("button", { name: "Send feedback" }).click()
    await expect(page.getByText("Feedback sent")).toBeVisible()
    await page.setViewportSize({ width: 390, height: 844 })
    await page.emulateMedia({ colorScheme: "light" })
    await expect(page.locator("html")).not.toHaveClass(/dark/)
    await expect(page.getByRole("button", { name: "Open conversations" })).toBeVisible()
    await capture("mobile")
    await citation.last().click()
    await expect(page.getByRole("dialog", { name: "Evidence" })).toBeVisible()
    await expect(evidence.getByRole("article")).toContainText("every Friday")
    await capture("mobile-evidence")
  } finally {
    api.stdin.end()
    await stopped
  }
  expect(api.exitCode).toBe(0)
})
