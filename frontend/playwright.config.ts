import { defineConfig } from "@playwright/test"

const baseURL = "http://127.0.0.1:4173"
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: {
    baseURL,
    ...(process.env.PLAYWRIGHT_CHANNEL ? { channel: process.env.PLAYWRIGHT_CHANNEL } : {}),
  },
  webServer: {
    command: "npm run preview -- --port 4173 --strictPort",
    url: baseURL,
    timeout: 60000,
  },
  projects: [
    {
      name: "tablet",
      use: { viewport: { width: 820, height: 1080 }, hasTouch: true, isMobile: true },
    },
    { name: "desktop", use: { viewport: { width: 1440, height: 960 } } },
    {
      name: "mobile",
      use: { viewport: { width: 375, height: 812 }, hasTouch: true, isMobile: true },
    },
  ],
})
