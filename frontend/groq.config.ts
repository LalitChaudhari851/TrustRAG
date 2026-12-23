import { defineConfig } from "@playwright/test"
import backend from "./backend.config"

export default defineConfig({
  ...backend,
  testMatch: "**/chat.groq.ts",
  projects: [{ name: "Groq", use: { viewport: { width: 1440, height: 960 } } }],
  retries: 0,
  workers: 1,
})
