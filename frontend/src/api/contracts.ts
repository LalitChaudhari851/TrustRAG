import { z } from "zod"
import type { components } from "./generated"

export type Thread = components["schemas"]["ThreadDetail"]
export type Source = components["schemas"]["SourceItem"]
export type ChatRequest = components["schemas"]["ChatStreamRequest"]
export const documentId = z.string().regex(/^[a-f0-9]{32}$/)
export const documentItem = z.object({
  id: documentId,
  name: z.string().min(1),
  size: z.number().int().positive(),
  received: z.number().int().nonnegative(),
  created_at: z.iso.datetime({ offset: true }),
  status: z.enum(["uploading", "indexing", "ready", "failed", "cleanup_required"]),
  chunks: z.number().int().nonnegative(),
  suggestions: z.array(z.string()).default([]),
}) satisfies z.ZodType<components["schemas"]["Document"]>
export type LibraryItem = z.infer<typeof documentItem>
export const fileTypes: Record<string, string> = {
  txt: "text/plain",
  pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

// Constrain the future browser transport to a same-origin path, with no traversal.
export const apiPrefix = z
  .string()
  .regex(/^\/[a-zA-Z0-9_-]+(?:\/[a-zA-Z0-9_-]+)*$/)
  .default("/api")
export const readiness = z.object({ status: z.literal("ready") })
export const chatRequest = z
  .object({
    q: z
      .string()
      .trim()
      .refine((value) => Array.from(value).length >= 1 && Array.from(value).length <= 8000),
    thread_id: z
      .string()
      .refine((value) => Array.from(value).length >= 1 && Array.from(value).length <= 128)
      .nullable()
      .exactOptional(),
    retrieval_mode: z.enum(["tinybert", "rrf", "fusion"]).nullable().exactOptional(),
  })
  .strict() satisfies z.ZodType<ChatRequest>
export const sourceItem = z.object({
  id: z.string(),
  source: z.string(),
  section: z.string(),
  page: z.number().int().nullable().exactOptional(),
  snippet: z.string().refine((value) => Array.from(value).length <= 300),
}) satisfies z.ZodType<Source>

export const threadSummary = z.object({
  id: z.string().min(1),
  title: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
}) satisfies z.ZodType<components["schemas"]["ThreadSummary"]>

export const threadDetail = threadSummary.extend({
  messages: z.array(
    z.object({
      role: z.enum(["user", "assistant"]),
      id: z.string().min(1),
      created_at: z.string(),
      content: z.string(),
      sources: z.array(sourceItem).nullable().exactOptional(),
      turn_status: z.enum(["pending", "completed", "failed"]).nullable().exactOptional(),
      reply_to: z.string().nullable().exactOptional(),
    }),
  ),
}) satisfies z.ZodType<Thread>

export type Feedback = components["schemas"]["FeedbackRequest"]
export const feedbackRequest = z
  .object({
    message_id: z.string().min(1).max(128),
    rating: z.enum(["up", "down"]),
    comment: z
      .string()
      .refine((value) => Array.from(value).length <= 4000)
      .nullable()
      .exactOptional(),
  })
  .strict() satisfies z.ZodType<Feedback>
export const feedbackResponse = z.object({
  status: z.literal("ok"),
  feedback_id: z.string().min(1),
}) satisfies z.ZodType<components["schemas"]["FeedbackResponse"]>
