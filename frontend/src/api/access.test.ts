import { beforeEach, expect, it, vi } from "vitest"
import { createAccess, errorText } from "./access"
const ok = () =>
  Response.json({ GUARD_MODE: "single_call", RETRIEVAL_MODE: "fusion", model_warnings: [] })
const reject = (status = 401) => Response.json({ detail: "sensitive diagnostic" }, { status })
const fetcher = vi.fn<typeof fetch>()
beforeEach(() => {
  fetcher.mockReset()
  vi.stubGlobal("isSecureContext", true)
  vi.stubGlobal("fetch", fetcher)
})
it("defaults to read-only and cancels document access when a key is revoked", async () => {
  const denied = vi.fn()
  const auth = createAccess(denied)
  fetcher
    .mockResolvedValueOnce(reject())
    .mockResolvedValueOnce(ok())
    .mockResolvedValueOnce(reject(403))
  expect(await auth.validate("private")).toBe(false)
  const signal = new AbortController().signal
  await expect(auth.deleteDocument("../other", signal)).rejects.toThrow()
  await expect(auth.documents(signal)).rejects.toThrow()
  expect(denied).toHaveBeenCalledTimes(1)
  await expect(auth.documents(signal)).rejects.toThrow()
  expect(fetcher).toHaveBeenCalledTimes(3)
})
it("never sends a key to an anonymous server", async () => {
  fetcher.mockResolvedValueOnce(ok())
  await expect(createAccess(vi.fn()).validate("private")).rejects.toThrow(/anonymous/)
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(fetcher.mock.calls[0]?.[1]?.headers).toEqual({})
})
it("refuses insecure origins and malformed input", async () => {
  vi.stubGlobal("isSecureContext", false)
  const auth = createAccess(vi.fn())
  await expect(auth.validate("private")).rejects.toThrow(/HTTPS/)
  vi.stubGlobal("isSecureContext", true)
  await expect(auth.validate("a\nb")).rejects.toThrow(/valid/)
  expect(fetcher).not.toHaveBeenCalled()
})
it("requires a valid configuration after a challenge", async () => {
  fetcher.mockResolvedValueOnce(reject()).mockResolvedValueOnce(Response.json({}))
  await expect(createAccess(vi.fn()).validate("private")).rejects.toThrow(/Unexpected/)
  expect(fetcher).toHaveBeenLastCalledWith(
    "/api/config",
    expect.objectContaining({
      headers: { "X-API-Key": "private" },
      cache: "no-store",
      credentials: "omit",
      mode: "same-origin",
      redirect: "error",
    }),
  )
})
it.each([401, 403])("invalidates protected reads on %i", async (status) => {
  const denied = vi.fn()
  const auth = createAccess(denied)
  fetcher
    .mockResolvedValueOnce(reject())
    .mockResolvedValueOnce(ok())
    .mockResolvedValueOnce(reject(status))
  await auth.validate("private")
  await expect(auth.threads(new AbortController().signal)).rejects.toThrow()
  expect(denied).toHaveBeenCalledTimes(1)
  await expect(auth.threads(new AbortController().signal)).rejects.toThrow()
  expect(fetcher).toHaveBeenCalledTimes(3)
})
it("cancels old reads and discards late responses", async () => {
  const auth = createAccess(vi.fn())
  fetcher
    .mockResolvedValueOnce(reject())
    .mockResolvedValueOnce(ok())
    .mockResolvedValueOnce(Response.json([]))
  await auth.validate("private")
  const late = auth.threads(new AbortController().signal)
  auth.close()
  expect(fetcher.mock.calls.at(-1)?.[1]?.signal?.aborted).toBe(true)
  await expect(late).rejects.toThrow()
})
it("keeps internal errors out of the interface", () => {
  expect(errorText(new Error("sensitive diagnostic"))).not.toMatch(/sensitive/)
})
it("rejects mismatched thread responses, unsafe paths and inaccessible threads without replacing the key", async () => {
  const denied = vi.fn()
  const auth = createAccess(denied)
  fetcher
    .mockResolvedValueOnce(reject())
    .mockResolvedValueOnce(ok())
    .mockResolvedValueOnce(
      Response.json({
        id: "other",
        title: "other",
        updated_at: "t",
        created_at: "t",
        messages: [],
      }),
    )
    .mockResolvedValueOnce(reject(403))
  await auth.validate("private")
  const { signal } = new AbortController()
  await expect(auth.history("one", signal)).rejects.toThrow(/unavailable/)
  await expect(auth.remove("../one", signal)).rejects.toThrow(/unavailable/)
  await expect(auth.history("one", signal)).rejects.toThrow(/unavailable/)
  expect(fetcher).toHaveBeenCalledTimes(4)
  expect(denied).not.toHaveBeenCalled()
})
it("rejects a delayed detail response even when the transport ignores abort", async () => {
  const auth = createAccess(vi.fn())
  fetcher
    .mockResolvedValueOnce(reject())
    .mockResolvedValueOnce(ok())
    .mockResolvedValueOnce(
      Response.json({ id: "one", title: "old", updated_at: "t", created_at: "t", messages: [] }),
    )
  await auth.validate("private")
  const controller = new AbortController()
  const late = auth.history("one", controller.signal)
  controller.abort()
  await expect(late).rejects.toThrow()
})
