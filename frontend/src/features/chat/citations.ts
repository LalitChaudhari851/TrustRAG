import type { Root, ElementContent } from "hast"
import type { Completion } from "@/api/stream"

export type AnswerReceipt = Omit<Completion, "outcome"> & { outcome?: Completion["outcome"] }
export type EvidenceSet = { question: string; receipt: AnswerReceipt }
export type OpenEvidence = (set: EvidenceSet, number: number, trigger: HTMLButtonElement) => void

// References are one-based array positions, never inferred from filenames or ID suffixes.
export function resolveCitation(receipt: AnswerReceipt, number: number) {
  const item = receipt.sources[number - 1]
  if (!item || receipt.invalid_citation_numbers?.includes(number)) return
  if (receipt.cited_source_ids && !receipt.cited_source_ids.includes(item.id)) return
  return item
}

// Command-only responses can lose visible references when the API strips formatting.
export function citedNumbers(receipt: AnswerReceipt) {
  const numbers: number[] = []
  for (const id of new Set(receipt.cited_source_ids)) {
    const position = receipt.sources.findIndex((source) => source.id === id)
    if (position < 0 || receipt.sources.some((source, i) => i !== position && source.id === id))
      continue
    if (resolveCitation(receipt, position + 1)) numbers.push(position + 1)
  }
  return numbers
}

// Transform only rendered prose. Do not rewrite the Markdown or its copyable text.
function split(node: ElementContent): ElementContent[] {
  if (node.type === "element" && !["a", "code", "pre", "button"].includes(node.tagName)) {
    node.children = node.children.flatMap(split)
  }
  if (node.type !== "text") return [node]
  const parts: ElementContent[] = []
  let offset = 0
  for (const match of node.value.matchAll(/\[(\d{1,6})\]/g)) {
    if (match.index > offset)
      parts.push({ type: "text", value: node.value.slice(offset, match.index) })
    parts.push({
      type: "element",
      tagName: "button",
      properties: { value: match[1] },
      children: [{ type: "text", value: match[0] }],
    })
    offset = match.index + match[0].length
  }
  if (!offset) return [node]
  if (offset < node.value.length) parts.push({ type: "text", value: node.value.slice(offset) })
  return parts
}
export function citationPlugin() {
  return (tree: Root) => {
    for (const child of tree.children) if (child.type === "element") split(child)
  }
}
