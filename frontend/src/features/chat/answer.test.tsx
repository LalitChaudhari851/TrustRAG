import { it, expect } from "vitest"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { Answer, CopyButton } from "./answer"

it("renders Markdown without active HTML, embedded media, credentials or unsafe links", () => {
  const { container } = render(
    <Answer
      text={
        "**safe** <script>alert(1)</script> ![remote](https://example.org/image) [active](javascript:alert%281%29) [user](https://user:password@example.org) [ok](https://example.org)"
      }
    />,
  )
  expect(container.querySelector("script,img,iframe")).toBeNull()
  expect(container.querySelector("strong")).toHaveTextContent("safe")
  expect(screen.getAllByRole("link")).toHaveLength(1)
  expect(screen.getByRole("link")).toHaveAttribute("rel", "noopener noreferrer")
})
it("copies the original answer and the literal code separately", async () => {
  const user = userEvent.setup()
  const code = "def compare(x):\n    return x < 2"
  const answer = "**Example**\n\n```python\n" + code + "\n```"
  const { container } = render(
    <>
      <Answer text={answer} />
      <CopyButton label="Copy answer" text={answer} />
    </>,
  )
  expect(container.querySelector(".hljs-keyword")).toHaveTextContent("def")
  await user.click(screen.getByRole("button", { name: "Copy code" }))
  expect(await navigator.clipboard.readText()).toBe(code)
  await user.click(screen.getByRole("button", { name: "Copy answer" }))
  expect(await navigator.clipboard.readText()).toBe(answer)
})
