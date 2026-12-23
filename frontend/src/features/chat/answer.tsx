import { AnswerFeedback } from "./feedback"
import { memo, useEffect, useState } from "react"
import Markdown, { type Components } from "react-markdown"
import {
  citationPlugin,
  resolveCitation,
  citedNumbers,
  type EvidenceSet,
  type OpenEvidence,
} from "./citations"
import { Copy, Check, BookOpenText } from "lucide-react"
import { createLowlight } from "lowlight"
import bash from "highlight.js/lib/languages/bash"
import python from "highlight.js/lib/languages/python"
import javascript from "highlight.js/lib/languages/javascript"
import typescript from "highlight.js/lib/languages/typescript"
import json from "highlight.js/lib/languages/json"
import sql from "highlight.js/lib/languages/sql"
import yaml from "highlight.js/lib/languages/yaml"
import css from "highlight.js/lib/languages/css"
import xml from "highlight.js/lib/languages/xml"
import { Button } from "@/components/ui/button"

const colors = createLowlight({ bash, python, javascript, typescript, json, sql, yaml, css, xml })
colors.registerAlias({ bash: ["sh", "shell"] })
type Nodes = ReturnType<typeof colors.highlight>["children"]
function spans(nodes: Nodes) {
  return nodes.map((node, i): React.ReactNode => {
    if (node.type === "text") return node.value
    if (node.type !== "element") return null
    const classes = node.properties.className
    return (
      <span key={i} className={Array.isArray(classes) ? classes.join(" ") : undefined}>
        {spans(node.children)}
      </span>
    )
  })
}

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [feedback, setFeedback] = useState("")
  useEffect(() => {
    if (!feedback) return
    const id = setTimeout(() => setFeedback(""), 2000)
    return () => clearTimeout(id)
  }, [feedback])
  return (
    <Button
      variant="ghost"
      size="sm"
      aria-label={label}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text)
          setFeedback("Copied")
        } catch {
          setFeedback("Copy failed")
        }
      }}
    >
      {feedback === "Copied" ? <Check aria-hidden /> : <Copy aria-hidden />}
      <span aria-live="polite">{feedback || label}</span>
    </Button>
  )
}

const Code = memo(function Code({ language, text }: { language: string; text: string }) {
  let value: React.ReactNode = text
  if (colors.registered(language)) {
    try {
      value = spans(colors.highlight(language, text).children)
    } catch {
      /* Always retain literal code. */
    }
  }
  return (
    <div className="snippet">
      <div className="row">
        <span>{language || "text"}</span>
        <CopyButton label="Copy code" text={text} />
      </div>
      <pre tabIndex={0} aria-label="Code block">
        <code>{value}</code>
      </pre>
    </div>
  )
})
function safeLink(href: string) {
  try {
    const url = new URL(href)
    if (["https:", "http:"].includes(url.protocol) && !url.username && !url.password)
      return url.href
  } catch {
    /* Render untrusted destinations as text. */
  }
  return ""
}
const components: Components = {
  a: ({ href, children }) =>
    href ? (
      <a href={href} target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    ) : (
      <>{children}</>
    ),
  img: ({ alt }) => <>{alt}</>,
  pre: ({ node }) => {
    const code = node?.children[0]
    if (code?.type !== "element") return null
    const value = code.children[0]
    const language =
      String(code.properties.className ?? "")
        .match(/^language-([\w+-]{1,32})$/)?.[1]
        ?.toLowerCase() ?? ""
    return (
      <Code
        language={language}
        text={value?.type === "text" ? value.value.replace(/\n$/, "") : ""}
      />
    )
  },
}

type References = { set: EvidenceSet; open: OpenEvidence }
function Chip({ number, references }: { number: number; references: References }) {
  const { set, open } = references
  const card = resolveCitation(set.receipt, number)
  if (!card)
    return (
      <span className="missing-citation" title="Citation unavailable">
        [{number}]<span className="sr-only"> Citation unavailable</span>
      </span>
    )
  return (
    <button
      type="button"
      className="citation-chip"
      title={card.source}
      aria-label={"Open citation " + number + ", " + card.source}
      onClick={(event) => open(set, number, event.currentTarget)}
    >
      {number}
    </button>
  )
}

export const Answer = memo(function Answer({
  text,
  references,
}: {
  text: string
  references?: References | undefined
}) {
  const renderers: Components = references
    ? {
        ...components,
        button: ({ value }) => <Chip number={Number(value)} references={references} />,
      }
    : components
  return (
    <div className="answer">
      <Markdown
        skipHtml
        components={renderers}
        urlTransform={safeLink}
        rehypePlugins={references ? [citationPlugin] : []}
      >
        {text}
      </Markdown>
    </div>
  )
})

export function Content({
  text,
  references,
}: {
  text: string
  references: References | undefined
}) {
  const count = references?.set.receipt.sources.length ?? 0
  const cited = references ? citedNumbers(references.set.receipt) : []
  return (
    <>
      <Answer text={text} references={references} />
      {references && (
        <div className="answer-tools">
          {count > 0 && (
            <Button
              size="sm"
              variant="ghost"
              className="source-button"
              onClick={(event) =>
                references.open(references.set, cited[0] ?? 1, event.currentTarget)
              }
            >
              <BookOpenText aria-hidden />
              {count} {count === 1 ? "source" : "sources"}
            </Button>
          )}
          {!/\[\d{1,6}\]/.test(text) &&
            cited.map((number) => <Chip key={number} number={number} references={references} />)}
          <CopyButton label="Copy answer" text={text} />
          <AnswerFeedback
            key={references.set.receipt.message_id}
            id={references.set.receipt.message_id}
          />
        </div>
      )}
    </>
  )
}
