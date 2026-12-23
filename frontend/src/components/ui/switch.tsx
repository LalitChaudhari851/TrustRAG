import type { ComponentPropsWithoutRef } from "react"
export function Switch(props: Omit<ComponentPropsWithoutRef<"input">, "type" | "role">) {
  return <input {...props} className="switch" role="switch" type="checkbox" />
}
