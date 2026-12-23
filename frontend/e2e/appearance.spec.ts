import { test, expect } from "@playwright/test"

test("keyboard theme, saved choices and reset", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" })
  await mockApi(page)
  await page.goto("/appearance")
  await signIn(page)
  await page.getByRole("radio", { name: "Light" }).focus()
  await page.keyboard.press("ArrowRight")
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked()
  await page.getByRole("switch").click()
  await page.getByText("Large", { exact: true }).click()
  await page.reload()
  await signIn(page)
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.getByRole("switch")).not.toBeChecked()
  await expect(page.locator("html")).toHaveAttribute("data-size", "Large")
  await page.getByRole("button", { name: "Reset to defaults" }).click()
  await expect(page.getByRole("radio", { name: "System" })).toBeChecked()
  await expect(page.getByRole("switch")).toBeChecked()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test("local component form and route changes never send a question", async ({ page }) => {
  const calls: string[] = []
  page.on("request", (request) => {
    if (request.method() === "POST") calls.push(request.url())
  })
  await mockApi(page)
  await page.goto("/appearance")
  await signIn(page)
  await page.getByRole("link", { name: "Components" }).click()
  await page.getByRole("button", { name: "Validate" }).click()
  await expect(page.getByText(/Enter between/)).toBeVisible()
  await page.getByRole("textbox").fill("hello")
  await page.getByRole("button", { name: "Validate" }).click()
  await expect(page.getByText("Valid length · 5 characters")).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.goBack()
  await expect(page.getByRole("heading", { name: "Appearance" })).toBeVisible()
  expect(calls).toEqual([])
})

import { mockApi, signIn } from "./fixtures"
