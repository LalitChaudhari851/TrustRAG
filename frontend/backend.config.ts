import { defineConfig } from "@playwright/test"
import common from "./playwright.config"

process.env.TRUSTRAG_LOCAL_PORT = "18087"
export default defineConfig({
  ...common,
  testMatch: "**/auth.backend.ts",
  projects: [{ name: "FastAPI", use: { viewport: { width: 1440, height: 960 } } }],
  webServer: {
    command: "npm run preview -- --port 4187 --strictPort",
    url: "http://127.0.0.1:4187",
    timeout: 60000,
  },
  use: { ...common.use, baseURL: "http://127.0.0.1:4187" },
})
