import { useLayoutEffect, useRef, useState } from "react"
import { ThumbsUp, ThumbsDown, Check } from "lucide-react"
import { Modal } from "@/components/ui/modal"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/features/auth/context"
import { errorText } from "@/api/access"
import type { Feedback } from "@/api/contracts"

type Rating = Feedback["rating"]
export function AnswerFeedback({ id }: { id: string }) {
  const [rating, choose] = useState<Rating>()
  const [saved, setSaved] = useState<Rating>()
  if (saved)
    return (
      <span className="rating-saved" role="status">
        <Check aria-hidden size={15} />
        Feedback sent
      </span>
    )
  return (
    <>
      {(["up", "down"] as const).map((value) => {
        const Icon = value === "up" ? ThumbsUp : ThumbsDown
        const label = value === "up" ? "Helpful" : "Not helpful"
        return (
          <Button
            key={value}
            className="rate"
            size="icon"
            variant="ghost"
            title={label}
            aria-label={label}
            aria-haspopup="dialog"
            onClick={() => choose(value)}
          >
            <Icon aria-hidden />
          </Button>
        )
      })}
      {rating && (
        <FeedbackForm
          id={id}
          rating={rating}
          close={() => choose(undefined)}
          saved={() => setSaved(rating)}
        />
      )}
    </>
  )
}

function FeedbackForm({
  id,
  rating,
  close,
  saved,
}: {
  id: string
  rating: Rating
  close: () => void
  saved: () => void
}) {
  const { connection } = useAuth()
  const [comment, edit] = useState("")
  const [pending, setPending] = useState(false)
  const [error, fail] = useState("")
  const active = useRef<AbortController>()
  useLayoutEffect(
    () => () => {
      active.current?.abort()
    },
    [],
  )
  async function submit() {
    if (!connection || pending) return
    const controller = new AbortController()
    active.current = controller
    setPending(true)
    fail("")
    try {
      await connection.feedback(
        { message_id: id, rating, comment: comment.trim() || null },
        controller.signal,
      )
      if (!controller.signal.aborted) saved()
    } catch (error) {
      if (!controller.signal.aborted) {
        fail(errorText(error))
        setPending(false)
      }
    }
  }
  return (
    <Modal position="center" label="Answer feedback" close={close}>
      <form
        className="conversation-form"
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <h2>{rating === "up" ? "Helpful answer" : "Unhelpful answer"}</h2>
        <label>
          Comment (optional)
          <textarea
            value={comment}
            maxLength={4000}
            rows={4}
            onChange={(event) => edit(event.target.value)}
            disabled={pending}
            placeholder="What worked or could be improved?"
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <div>
          <Button variant="ghost" onClick={close} disabled={pending}>
            Cancel
          </Button>
          <Button type="submit" disabled={pending}>
            {pending ? "Sending…" : "Send feedback"}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
