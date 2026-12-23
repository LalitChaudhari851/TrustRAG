import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import { Content } from "./answer"
import { citedNumbers, resolveCitation, type EvidenceSet } from "./citations"

const source = {
  id: "doc-1",
  source: "guide.md",
  page: 2,
  section: "Setup",
  snippet: "Install the tool.",
}
const set: EvidenceSet = {
  question: "How?",
  receipt: {
    message_id: "a",
    outcome: "generated",
    sources: [source, { ...source, id: "p", page: null, section: "Run" }],
    cited_source_ids: ["p"],
    invalid_citation_numbers: [8],
  },
}
it("maps repeated references by position in Markdown prose alone", async () => {
  const open = vi.fn()
  const user = userEvent.setup()
  const { container } = render(
    <Content
      references={{ set, open }}
      text={
        "Use **this [2]** [2] [8] [1]. See [2](https://example.org). \u0060[2]\u0060\n\n~~~sh\necho [2]\n~~~"
      }
    />,
  )
  const chips = screen.getAllByRole("button", { name: "Open citation 2, guide.md" })
  expect(chips).toHaveLength(2)
  expect(screen.getByRole("link")).toHaveTextContent("2")
  expect(container.querySelector("pre")).toHaveTextContent("echo [2]")
  expect(screen.getAllByTitle("Citation unavailable")).toHaveLength(2)
  await user.click(chips[1]!)
  expect(open).toHaveBeenCalledWith(set, 2, chips[1])
})
it("keeps command-only attributions separate from copied text", async () => {
  const user = userEvent.setup()
  render(<Content references={{ set, open: vi.fn() }} text="tool --version" />)
  expect(screen.getByRole("button", { name: "Open citation 2, guide.md" })).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Copy answer" }))
  expect(await navigator.clipboard.readText()).toBe("tool --version")
})
it("never guesses the index of missing or ambiguous IDs", () => {
  const receipt = {
    ...set.receipt,
    cited_source_ids: ["doc-1", "unknown"],
    sources: [source, source],
  }
  expect(citedNumbers(receipt)).toEqual([])
  expect(resolveCitation(receipt, 0)).toBeUndefined()
  expect(resolveCitation(receipt, 2)).toBe(source)
  expect(resolveCitation({ ...receipt, invalid_citation_numbers: [2] }, 2)).toBeUndefined()
})
it("does not activate a partial answer", () => {
  render(<Content references={undefined} text="Partial [2]" />)
  expect(screen.queryByRole("button")).toBeNull()
})
