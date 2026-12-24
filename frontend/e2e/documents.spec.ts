import { expect, test } from "@playwright/test"
import { config, menu, mockApi, signIn } from "./fixtures"

const doc = {
  id: "a".repeat(32),
  name: "Field guide.txt",
  size: 1024,
  received: 512,
  created_at: "2026-12-01T00:00:00Z",
  chunks: 0,
  status: "uploading",
}
test("suggestions use only ready uploads in the current workspace and draft a scoped question", async ({
  page,
}) => {
  await mockApi(page)
  await page.route("**/api/config", (route) =>
    route.fulfill(
      route.request().headers()["x-api-key"]
        ? { json: { ...config, can_manage_documents: true } }
        : { status: 401 },
    ),
  )
  const ready = { ...doc, status: "ready", received: 1024, chunks: 1 }
  await page.route("**/api/v1/documents", (route) =>
    route.fulfill({
      json:
        route.request().headers()["x-api-key"] === "demo"
          ? [
              { ...ready, name: "Example_Resume.pdf" },
              { ...ready, id: "b".repeat(32), name: "Leave Policy.docx" },
              { ...doc, id: "c".repeat(32), name: "Pending.txt" },
            ]
          : [{ ...ready, name: "Notes.txt" }],
    }),
  )
  await page.goto("/")
  await signIn(page)
  const picker = page.getByRole("combobox", { name: "Suggestions for" })
  await expect(picker.locator("option")).toHaveText(["Example_Resume.pdf", "Leave Policy.docx"])
  const draft = page.getByLabel("Draft a question")
  await page.getByRole("button", { name: "Which skills are listed?" }).click()
  await expect(draft).toHaveValue('In "Example_Resume.pdf", which skills are listed?')
  await expect(draft).toBeFocused()
  await picker.selectOption({ label: "Leave Policy.docx" })
  await page.getByRole("button", { name: "Who does this apply to?" }).click()
  await expect(draft).toHaveValue('In "Leave Policy.docx", who does this apply to?')
  await menu(page)
  await page.getByRole("button", { name: "Sign out" }).click()
  await signIn(page, "other")
  await expect(picker.locator("option")).toHaveText(["Notes.txt"])
  await expect(draft).toHaveValue("")
  await expect(page.getByRole("button", { name: "Summarize the main points." })).toBeVisible()
})

test("upload, progress, search and confirmed deletion are scoped to the signed-in workspace", async ({
  page,
}, info) => {
  await mockApi(page)
  await page.route("**/api/config", (route) => {
    const key = route.request().headers()["x-api-key"]
    return route.fulfill(
      key ? { json: { ...config, can_manage_documents: key === "demo" } } : { status: 401 },
    )
  })
  let rows: (typeof doc)[] = []
  let finish!: () => void
  const waiting = new Promise<void>((resolve) => {
    finish = resolve
  })
  let posts = 0,
    deletes = 0
  await page.route("**/api/v1/documents", async (route) => {
    const req = route.request()
    expect(req.headers()["x-api-key"]).toBe("demo")
    if (req.method() === "GET") return route.fulfill({ json: rows })
    expect(req.headers()["x-file-name"]).toBe("Field%20guide.txt")
    expect(req.postDataBuffer()?.length).toBe(1024)
    posts++
    rows = [doc]
    await waiting
    rows = [{ ...doc, received: 1024, status: "ready", chunks: 2 }]
    await route.fulfill({ status: 201, json: rows[0] })
  })
  await page.route("**/api/v1/documents/" + doc.id, (route) => {
    expect(route.request().method()).toBe("DELETE")
    deletes++
    rows = []
    return route.fulfill({ status: 204 })
  })
  await page.goto("/")
  await signIn(page)
  await menu(page)
  await page.getByRole("link", { name: "Documents" }).click()
  await expect(page.getByText("No documents uploaded yet.")).toBeVisible()
  await page
    .locator("input[type=file]")
    .setInputFiles({ name: "invalid.csv", mimeType: "text/csv", buffer: Buffer.from("no") })
  await expect(page.getByRole("alert")).toContainText("Choose one")
  expect(posts).toBe(0)
  const dataTransfer = await page.evaluateHandle(() => {
    const transfer = new DataTransfer()
    transfer.items.add(new File(["x".repeat(1024)], "Field guide.txt", { type: "text/plain" }))
    return transfer
  })
  await page.getByText("Drop a document here").dispatchEvent("drop", { dataTransfer })
  try {
    await expect(page.getByText("Uploading 50%")).toBeVisible()
    rows = [{ ...doc, received: 1024, status: "indexing" }]
    await expect(page.getByText("Indexing", { exact: true })).toBeVisible()
    await expect(page.getByRole("button", { name: "Delete Field guide.txt" })).toBeDisabled()
  } finally {
    finish()
  }
  await expect(page.getByText("Ready", { exact: true })).toBeVisible()
  expect(posts).toBe(1)
  if (info.project.name === "mobile") await page.emulateMedia({ colorScheme: "dark" })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  if (process.env.TRUSTRAG_SCREENSHOTS === "1")
    await page.screenshot({
      path: "../scratch/p4-" + info.project.name + ".png",
      animations: "disabled",
    })
  const filter = page.getByRole("searchbox")
  await filter.fill("other")
  await expect(page.getByText("No matching documents.")).toBeVisible()
  await filter.fill("FIELD")
  const remove = page.getByRole("button", { name: "Delete Field guide.txt" })
  await remove.click()
  await page.getByRole("button", { name: "Cancel" }).click()
  expect(deletes).toBe(0)
  await remove.click()
  await page.getByRole("button", { name: "Delete document", exact: true }).click()
  await expect(page.getByText("No documents uploaded yet.")).toBeVisible()
  expect(deletes).toBe(1)
  await page.getByRole("button", { name: "Sign out" }).click()
  await signIn(page, "other")
  await menu(page)
  await expect(page.getByRole("link", { name: "Documents" })).toHaveCount(0)
})
