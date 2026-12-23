import { LoaderCircle } from "lucide-react"
import { useEffect, type ComponentProps } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Chat } from "@/features/chat/chat"
import { useAuth } from "@/features/auth/context"
import { ThreadUnavailable, errorText } from "@/api/access"
import { Button } from "@/components/ui/button"

type Props = Omit<ComponentProps<typeof Chat>, "initial"> & { id: string }

export function SavedConversation({ id, ...props }: Props) {
  const { connection } = useAuth()
  const client = useQueryClient()
  const generation = connection!.generation
  const history = useQuery({
    queryKey: ["conversation", generation, id],
    queryFn: ({ signal }) => connection!.history(id, signal),
    gcTime: 0,
    retry: false,
    networkMode: "always",
    refetchOnReconnect: false,
    refetchOnWindowFocus: false,
  })
  const missing = history.error instanceof ThreadUnavailable
  useEffect(() => {
    if (missing) void client.invalidateQueries({ queryKey: ["threads", generation] })
  }, [client, generation, missing])
  if (history.isError)
    return (
      <div className="history-error">
        <p role="alert">{errorText(history.error)}</p>
        <Button variant="outline" onClick={() => void history.refetch()}>
          Retry
        </Button>
        <Button onClick={props.onUnavailable}>New chat</Button>
      </div>
    )
  if (!history.data || history.isFetching)
    return (
      <p className="loading-history" role="status">
        <LoaderCircle aria-hidden size={18} className="animate-spin" />
        Loading conversation…
      </p>
    )
  return <Chat {...props} initial={history.data} />
}
