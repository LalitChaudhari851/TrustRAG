import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { RouterProvider } from "react-router-dom"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import "@fontsource-variable/geist"
import "@fontsource-variable/geist-mono"
import "./styles.css"
import "./workspace.css"
import { makeRouter } from "./routes"
import { apiPrefix } from "./api/contracts"

apiPrefix.parse(import.meta.env.VITE_API_BASE_PATH)
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
    mutations: { retry: false },
  },
})
const router = makeRouter()
const root = document.getElementById("root")
if (!root) throw new Error("Missing application root")
createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
