import { describe, it, expect } from "vitest"
import { apiPrefix, chatRequest, documentItem, readiness, sourceItem } from "./contracts"
import { methodCounts } from "./method-counts"

describe("TrustRAG contracts", () => {
  it("uses only a local API prefix", () => {
    expect(apiPrefix.parse(undefined)).toBe("/api")
    for (const path of [
      "https://host",
      "//host",
      "/a/../b",
      "/api?key=x",
      "/api#key",
      "/api%2Fpath",
    ]) {
      expect(apiPrefix.safeParse(path).success).toBe(false)
    }
  })
  it("keeps health and readiness separate", () => {
    expect(readiness.safeParse({ message: "live" }).success).toBe(false)
    expect(readiness.safeParse({ status: "ready" }).success).toBe(true)
  })
  it("checks trimmed question length, mode and thread ID", () => {
    expect(chatRequest.parse({ q: "  test  ", retrieval_mode: "rrf" }).q).toBe("test")
    for (const data of [
      { q: "  " },
      { q: "a".repeat(8001) },
      { q: "a", retrieval_mode: "other" },
      { q: "a", thread_id: "" },
      { q: "a", return_trace: true },
    ]) {
      expect(chatRequest.safeParse(data).success).toBe(false)
    }
  })
  it("allows nullable pages and bounded excerpts", () => {
    const source = {
      id: "doc-1",
      source: "example.txt",
      section: "General",
      page: null,
      snippet: "a".repeat(300),
    }
    expect(sourceItem.safeParse(source).success).toBe(true)
    expect(sourceItem.safeParse({ ...source, snippet: source.snippet + "a" }).success).toBe(false)
  })
  it("rejects unsafe document IDs and unknown ingestion states", () => {
    const row = {
      id: "1".repeat(32),
      name: "Example.pdf",
      size: 256,
      received: 256,
      chunks: 1,
      status: "ready",
      created_at: "2026-12-01T10:00:00Z",
      suggestions: [],
    }
    expect(documentItem.parse(row)).toEqual(row)
    expect(documentItem.safeParse({ ...row, id: "../other" }).success).toBe(false)
    expect(documentItem.safeParse({ ...row, status: "unknown" }).success).toBe(false)
  })
  it("counts methods from the reviewed API", () => {
    expect(methodCounts).toEqual([
      { method: "GET", count: 8 },
      { method: "POST", count: 4 },
      { method: "DELETE", count: 2 },
    ])
  })
})
