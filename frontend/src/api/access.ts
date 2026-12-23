import { httpFailure, StreamError } from "./chat-failure"
import { z } from "zod"
import {
  apiPrefix,
  documentItem,
  documentId,
  fileTypes,
  readiness,
  chatRequest,
  type ChatRequest,
  type Feedback,
  threadSummary,
  threadDetail,
  feedbackRequest,
  feedbackResponse,
} from "./contracts"
import { consume, type Observer } from "./stream"

const prefix = apiPrefix.parse(import.meta.env.VITE_API_BASE_PATH)
const configuration = z.object({
  can_manage_documents: z.boolean().default(false),
  GUARD_MODE: z.string().min(1),
  RETRIEVAL_MODE: z.string().min(1),
  model_warnings: z.array(z.string()),
})
export type Summary = z.infer<typeof threadSummary>

export class AccessError extends Error {}
export function errorText(error: unknown) {
  return error instanceof AccessError
    ? error.message
    : "Cannot reach TrustRAG. Check your connection and try again."
}
export class ThreadUnavailable extends AccessError {
  constructor() {
    super("Conversation unavailable. It may have been deleted or access changed.")
  }
}
function threadPath(id: string): `/v1/threads/${string}` {
  if (!id || Array.from(id).length > 128 || id === "." || id === ".." || /[\\/]/.test(id))
    throw new ThreadUnavailable()
  return `/v1/threads/${encodeURIComponent(id)}`
}
function failure(status: number) {
  if (status === 401)
    return new AccessError("This API key was rejected. Check the key and try again.")
  if (status === 403)
    return new AccessError("This key has no workspace access. Contact your administrator.")
  if (status === 429) return new AccessError("Too many requests. Wait before trying again.")
  return new AccessError("TrustRAG is unavailable. Try again later.")
}

type PrivatePath =
  | "/v1/documents"
  | `/v1/documents/${string}`
  | "/v1/threads"
  | "/v1/chat/stream"
  | "/v1/feedback"
  | ReturnType<typeof threadPath>
type Endpoint = "/config" | "/ready" | PrivatePath
async function request(
  path: Endpoint,
  signal: AbortSignal,
  key?: string,
  payload?: ChatRequest | Feedback | File,
  method: "GET" | "POST" | "DELETE" = payload ? "POST" : "GET",
) {
  return fetch(prefix + path, {
    method,
    ...(payload ? { body: payload instanceof File ? payload : JSON.stringify(payload) } : {}),
    headers: {
      ...(key ? { "X-API-Key": key } : {}),
      ...(payload instanceof File
        ? {
            "X-File-Name": encodeURIComponent(payload.name),
            "Content-Type":
              fileTypes[payload.name.split(".").pop()!.toLowerCase()] ?? "application/octet-stream",
          }
        : payload
          ? {
              "Content-Type": "application/json",
              Accept: path === "/v1/chat/stream" ? "text/event-stream" : "application/json",
            }
          : {}),
    },
    credentials: "omit",
    redirect: "error",
    mode: "same-origin",
    cache: "no-store",
    referrerPolicy: "no-referrer",
    signal,
  })
}
function read(path: Endpoint, signal: AbortSignal, key?: string) {
  return request(path, AbortSignal.any([signal, AbortSignal.timeout(12000)]), key)
}
async function data<T>(response: Response, schema: z.ZodType<T>, status = 200): Promise<T> {
  if (response.status !== status) throw failure(response.status)
  if (response.headers.get("content-type")?.split(";")[0]?.trim() === "application/json") {
    const result = schema.safeParse(await response.json().catch(() => null))
    if (result.success) return result.data
  }
  throw new AccessError("Unexpected response from TrustRAG. Check the API connection.")
}

export async function checkReadiness(signal: AbortSignal) {
  return data(await read("/ready", signal), readiness)
}

// The credential never enters React state, the query cache, a URL or an error.
export function createAccess(onDenied: (message: string) => void) {
  const lifetime = new AbortController()
  let secret = ""
  function close() {
    secret = ""
    lifetime.abort()
  }
  async function validate(key: string) {
    if (!window.isSecureContext) throw new AccessError("Open TrustRAG over HTTPS or localhost.")
    if (!/^[\x20-\x7e]+$/.test(key) || !key.trim()) throw new AccessError("Enter a valid API key.")
    const signal = lifetime.signal
    // A successful anonymous config response would otherwise accept any key.
    const probe = await read("/config", signal)
    if (probe.status !== 401) {
      if (probe.ok)
        throw new AccessError(
          "This server allows anonymous access. Ask your administrator to enable API keys.",
        )
      throw failure(probe.status)
    }
    const config = await data(await read("/config", signal, key.trim()), configuration)
    signal.throwIfAborted()
    secret = key.trim()
    return config.can_manage_documents
  }
  async function authorized(
    path: PrivatePath,
    signal: AbortSignal,
    payload?: ChatRequest | Feedback | File,
    method: "GET" | "POST" | "DELETE" = payload ? "POST" : "GET",
  ) {
    const combined = AbortSignal.any([
      lifetime.signal,
      signal,
      AbortSignal.timeout(
        payload instanceof File ? 300000 : path === "/v1/chat/stream" ? 180000 : 12000,
      ),
    ])
    combined.throwIfAborted()
    if (!secret) throw new AccessError("Sign in to view conversations.")
    const response = await request(path, combined, secret, payload, method)
    combined.throwIfAborted()
    if (
      (response.status === 403 || response.status === 404) &&
      (path.startsWith("/v1/threads/") || (payload && "thread_id" in payload && payload.thread_id))
    )
      throw new ThreadUnavailable()
    if (path === "/v1/feedback" && response.status === 404)
      throw new AccessError("This answer is no longer available.")
    if (response.status === 401 || response.status === 403) {
      close()
      onDenied(
        response.status === 401
          ? "Your API key is no longer accepted. Sign in again with a valid key. No message will be resent."
          : failure(403).message,
      )
    }
    if (path.startsWith("/v1/documents") && response.status !== 401 && response.status !== 403) {
      if (response.status === (method === "DELETE" ? 204 : method === "POST" ? 201 : 200))
        return { response, combined }
      if (response.status === 409)
        throw new AccessError(
          "Library busy, duplicate file or library full. Refresh before trying again.",
        )
      if (response.status === 404)
        throw new AccessError("Document unavailable. Refresh your library.")
      if ([400, 411, 413, 415, 422].includes(response.status))
        throw new AccessError(
          "Check the file name, format and size. Use a PDF, DOCX or UTF-8 TXT file up to 4 MiB.",
        )
      if (method === "DELETE")
        throw new AccessError(
          "Deletion could not be confirmed. Refresh and retry cleanup if needed.",
        )
    }
    if (response.status !== 200) {
      if (path === "/v1/chat/stream" && response.status !== 401 && response.status !== 403)
        throw httpFailure(response)
      throw failure(response.status)
    }
    return { response, combined }
  }
  async function threads(signal: AbortSignal) {
    const { response, combined } = await authorized("/v1/threads", signal)
    const items = await data(response, z.array(threadSummary))
    combined.throwIfAborted()
    return items
  }
  async function stream(input: ChatRequest, signal: AbortSignal, observer: Observer) {
    const payload = chatRequest.parse(input)
    const { response, combined } = await authorized("/v1/chat/stream", signal, payload)
    if (!payload.thread_id) {
      const id = response.headers.get("X-Thread-ID")
      if (!id || !/^[A-Za-z0-9_-]{1,128}$/.test(id)) {
        await response.body?.cancel()
        throw new StreamError("protocol")
      }
      observer.thread(id)
    }
    return consume(response, combined, observer)
  }
  async function history(id: string, signal: AbortSignal) {
    const { response, combined } = await authorized(threadPath(id), signal)
    const detail = await data(response, threadDetail)
    combined.throwIfAborted()
    if (detail.id !== id) throw new ThreadUnavailable()
    return detail
  }
  async function remove(id: string, signal: AbortSignal) {
    const { response, combined } = await authorized(threadPath(id), signal, undefined, "DELETE")
    await data(response, z.object({ status: z.literal("ok") }))
    combined.throwIfAborted()
  }
  async function feedback(input: Feedback, signal: AbortSignal) {
    const { response, combined } = await authorized(
      "/v1/feedback",
      signal,
      feedbackRequest.parse(input),
    )
    await data(response, feedbackResponse)
    combined.throwIfAborted()
  }
  async function documents(signal: AbortSignal) {
    const { response, combined } = await authorized("/v1/documents", signal)
    const rows = await data(response, z.array(documentItem))
    combined.throwIfAborted()
    return rows
  }
  async function upload(file: File, signal: AbortSignal) {
    const { response, combined } = await authorized("/v1/documents", signal, file)
    const item = await data(response, documentItem, 201)
    combined.throwIfAborted()
    return item
  }
  async function deleteDocument(id: string, signal: AbortSignal) {
    await authorized(`/v1/documents/${documentId.parse(id)}`, signal, undefined, "DELETE")
  }
  return {
    validate,
    close,
    threads,
    stream,
    history,
    remove,
    feedback,
    documents,
    upload,
    deleteDocument,
  }
}
export type Access = ReturnType<typeof createAccess>
