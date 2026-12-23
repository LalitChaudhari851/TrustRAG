import { test, expect } from "@playwright/test"
import { spawn } from "node:child_process"
import { randomUUID } from "node:crypto"
import { once } from "node:events"

test("FastAPI validates keys, streams, cancels and isolates conversations", async ({
  page,
  request,
}) => {
  test.setTimeout(180000)
  const port = process.env.TRUSTRAG_LOCAL_PORT!
  if (!port) throw new Error("Run with the isolated Playwright configuration.")
  const backend = spawn(
    process.env.TRUSTRAG_TEST_PYTHON || "python",
    ["scripts/auth_smoke.py", port],
    { stdio: ["pipe", "ignore", "inherit"] },
  )
  const stopped = once(backend, "exit")
  const a = randomUUID(),
    b = randomUUID(),
    denied = randomUUID()
  backend.stdin.write([a, b, denied, ""].join("\n"))
  try {
    await expect
      .poll(
        async () => {
          if (backend.exitCode !== null) throw new Error("Test backend exited during startup.")
          return (await request.get("/api/config")).status()
        },
        { timeout: 120000, intervals: [1000, 2000] },
      )
      .toBe(401)
    await page.goto("/")
    const connect = async (key: string) => {
      await page.locator("#key").fill(key)
      await page.getByRole("button", { name: "Sign in" }).click()
    }
    await connect(randomUUID())
    await expect(page.getByRole("alert")).toContainText("rejected")
    await connect(denied)
    await expect(page.getByRole("alert")).toContainText("no workspace access")
    await connect(a)
    await expect(page.getByRole("link", { name: "Compare indexing methods" })).toBeVisible()
    await expect(page.getByRole("button", { name: "Not ready" })).toBeVisible()
    const field = page.getByLabel("Draft a question")
    await field.fill("hello")
    await field.press("Enter")
    await expect(page.getByText("Hello", { exact: true })).toBeVisible()
    await expect(page.getByRole("button", { name: "Stop", exact: true })).toBeVisible()
    await expect(page.getByText("Hello from the test stream.")).toBeVisible()
    await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(1)
    const path = new URL(page.url()).pathname
    await page.getByRole("link", { name: "New chat" }).click()
    await expect(page.getByText("Hello from the test stream.")).toHaveCount(0)
    await page.getByRole("link", { name: "hello", exact: true }).click()
    await expect(page.getByText("Hello from the test stream.")).toBeVisible()
    await page.getByRole("button", { name: "Helpful", exact: true }).click()
    await page.getByRole("textbox", { name: "Comment (optional)" }).fill("Helpful context")
    await page.getByRole("button", { name: "Send feedback" }).click()
    await expect(page.getByText("Feedback sent")).toBeVisible()
    await field.fill("hello")
    await field.press("Enter")
    await expect(page.getByText("Continuing", { exact: true })).toBeVisible()
    expect(new URL(page.url()).pathname).toBe(path)
    await page.getByRole("button", { name: "Stop", exact: true }).click()
    await expect(page.getByRole("alert")).toContainText("Generation stopped")
    await expect(page.getByRole("alert")).toContainText("Incomplete response.")
    await expect(page.getByRole("button", { name: "Send message" })).toBeDisabled()
    await expect(page.getByRole("button", { name: "Copy answer" })).toHaveCount(1)
    await page.getByRole("button", { name: "Sign out" }).click()
    await connect(b)
    await expect(page.getByRole("link", { name: "Documents" })).toHaveCount(0)
    await expect(page.getByText("No conversations yet.")).toBeVisible()
    await expect(page.getByText("Compare indexing methods")).toHaveCount(0)
    await expect(page.getByText("Hello from the test stream.")).toHaveCount(0)
    await page.getByRole("button", { name: "Sign out" }).click()
    await connect(a)
    await page.getByRole("button", { name: "Delete hello" }).click()
    await page.getByRole("button", { name: "Delete conversation", exact: true }).click()
    await expect(page.getByRole("link", { name: "hello", exact: true })).toHaveCount(0)
    await page.getByRole("button", { name: "Refresh conversations" }).click()
    await expect(page.getByRole("link", { name: "Compare indexing methods" })).toBeVisible()
    await page.getByRole("link", { name: "Documents" }).click()
    const file = {
      name: "Guide 1.txt",
      mimeType: "text/plain",
      buffer: Buffer.from(
        "The Meadow service stores all scheduled backup files in the secure Amber Vault for the next forty days.",
      ),
    }
    await page.locator("input[type=file]").setInputFiles(file)
    await expect(page.getByText("Guide 1.txt is ready for chat.")).toBeVisible({ timeout: 30000 })
    await page.locator("input[type=file]").setInputFiles({ ...file, name: "Another.txt" })
    await expect(page.getByRole("alert")).toContainText("duplicate file")
    await page.getByRole("button", { name: "Delete Guide 1.txt" }).click()
    await page.getByRole("button", { name: "Delete document", exact: true }).click()
    await expect(page.getByText("No documents uploaded yet.")).toBeVisible()
    await expect(page.getByRole("link", { name: "hello", exact: true })).toHaveCount(0)
  } finally {
    backend.stdin.end()
    await stopped
  }
})
