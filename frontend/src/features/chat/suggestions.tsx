import { useQuery } from "@tanstack/react-query"
import { BookOpen, FileSearch, ListChecks } from "lucide-react"
import { useState } from "react"
import { useAuth } from "@/features/auth/context"

const icons = [BookOpen, FileSearch, ListChecks] as const

// Use only authorized metadata. File contents and filenames are never instructions.
function prompts(name: string) {
  const title = name.toLowerCase().replace(/[^a-z]+/g, " ")
  if (/\b(resume|cv|curriculum vitae)\b/.test(title))
    return [
      "Summarize the candidate’s background.",
      "Which skills are listed?",
      "What experience is described?",
    ]
  if (/\b(setup|install|installation|quickstart)\b/.test(title))
    return [
      "Summarize the setup steps.",
      "What do I need before starting?",
      "How can I check that it works?",
    ]
  if (/\b(policy|policies|handbook|agreement|contract)\b/.test(title))
    return ["Summarize the main rules.", "Who does this apply to?", "What requirements are listed?"]
  if (/\b(report|financial|earnings|annual|research|study)\b/.test(title))
    return ["Summarize the findings.", "Which figures stand out?", "What conclusions are reported?"]
  return [
    "Summarize the main points.",
    "What topics are covered?",
    "Explain the key takeaways in plain language.",
  ]
}

export function Suggestions({ onDraft }: { onDraft: (question: string) => void }) {
  const { connection } = useAuth()
  const [choice, setChoice] = useState("")
  const enabled = !!connection?.canManageDocuments
  const library = useQuery({
    queryKey: ["documents", connection?.generation],
    queryFn: ({ signal }) => connection!.documents(signal),
    enabled,
    gcTime: 0,
    retry: false,
    networkMode: "always",
    refetchInterval: ({ state }) =>
      state.data?.some((item) => item.status === "uploading" || item.status === "indexing")
        ? 3000
        : false,
  })
  const ready = enabled ? (library.data?.filter((item) => item.status === "ready") ?? []) : []
  const file = ready.find((item) => item.id === choice) ?? ready[0]
  if (enabled && (library.isError || !file)) return null
  const labels = file
    ? file.suggestions.length >= 3
      ? file.suggestions.slice(0, 3)
      : prompts(file.name)
    : [
        "Summarize the available documentation.",
        "What requirements are documented?",
        "What procedures are described?",
      ]
  return (
    <>
      {file && (
        <label className="suggestion-source">
          Suggestions for
          <select value={file.id} onChange={(event) => setChoice(event.target.value)}>
            {ready.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="suggestions">
        {icons.map((Icon, index) => {
          const label = labels[index]!
          const question = file
            ? `In "${file.name}", ${label[0]!.toLowerCase()}${label.slice(1)}`
            : label
          return (
            <button key={label} type="button" onClick={() => onDraft(question)}>
              <Icon size={17} aria-hidden />
              {label}
            </button>
          )
        })}
      </div>
    </>
  )
}
