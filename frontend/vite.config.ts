import { fileURLToPath, URL } from "node:url"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { defineConfig } from "vitest/config"

import { loadEnv } from "vite"
import { apiPrefix } from "./src/api/contracts.ts"

export default defineConfig(({ mode }) => {
  const prefix = apiPrefix.parse(loadEnv(mode, process.cwd()).VITE_API_BASE_PATH)
  const port = Number(process.env.TRUSTRAG_LOCAL_PORT ?? 8080)
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new Error("Invalid loopback API port")
  const proxy = {
    ["^" +
    prefix +
    "/(config|ready|v1/threads(?:/[^/?#]+)?|v1/chat/stream|v1/feedback|v1/documents(?:/[a-f0-9]{32})?)$"]:
      {
        target: "http://127.0.0.1:" + port,
        rewrite: (path: string) => path.slice(prefix.length),
      },
  }
  return {
    plugins: [react(), tailwindcss()],
    // Prebundle the lazy gallery's dependencies so its first visit avoids a server reload.
    optimizeDeps: { include: ["@hookform/resolvers/zod", "react-hook-form", "recharts"] },
    resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
    server: { host: "127.0.0.1", proxy },
    preview: { host: "127.0.0.1", proxy },
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test/setup.ts"],
      include: ["src/**/*.test.{ts,tsx}"],
      maxWorkers: 2,
    },
  }
})
