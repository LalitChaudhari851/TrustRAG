import { createBrowserRouter, type RouteObject } from "react-router-dom"
import { Shell, RouteError, Missing } from "./app"
import { Appearance } from "@/features/appearance/appearance"
import { Boundary, Protected } from "@/features/auth/boundary"
import { Connect } from "@/features/auth/connect"
import { Workspace } from "@/features/workspace/workspace"

export const routes: RouteObject[] = [
  {
    path: "/",
    Component: Boundary,
    ErrorBoundary: RouteError,
    children: [
      { index: true, Component: Connect },
      { path: "connect", Component: Connect },
      {
        Component: Protected,
        children: [
          { path: "chat/:threadId?", Component: Workspace },
          { path: "documents", lazy: () => import("@/features/documents/documents") },
          { path: "evaluations", lazy: () => import("@/features/evaluations/evaluations") },
          {
            Component: Shell,
            children: [
              { path: "appearance", Component: Appearance },
              { path: "components", lazy: () => import("@/features/components/gallery") },
            ],
          },
        ],
      },
      { path: "*", Component: Missing },
    ],
  },
]
export function makeRouter() {
  return createBrowserRouter(routes)
}
