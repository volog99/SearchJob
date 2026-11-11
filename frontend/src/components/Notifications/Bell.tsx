import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Bell as BellIcon } from "lucide-react"

import { NotificationsService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"

export default function Bell() {
  const { active } = useActiveProfile()
  const queryClient = useQueryClient()
  const id = active?.id ?? ""
  const notes = useQuery({
    queryKey: [K.notifications, id],
    queryFn: () =>
      NotificationsService.listNotifications({
        path: { profile_id: id },
        query: { unread: true },
      }).then((r) => r.data),
    enabled: Boolean(id),
    refetchInterval: 60000,
  })
  const read = useMutation({
    mutationFn: (nid: string) =>
      NotificationsService.markRead({ path: { notification_id: nid } }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.notifications, id] }),
  })
  const list = notes.data ?? []
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={`Notifiche (${list.length})`}
          className="relative"
        >
          <BellIcon className="size-5" />
          {list.length > 0 && (
            <span className="absolute -right-0.5 -top-0.5 rounded-full bg-destructive px-1 text-xs text-background">
              {list.length}
            </span>
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80">
        {list.length === 0 && (
          <div className="p-3 text-sm text-muted-foreground">
            Nessuna notifica nuova.
          </div>
        )}
        {list.map((n) => (
          <DropdownMenuItem
            disabled={read.isPending}
            key={n.id}
            asChild
            onSelect={() => read.mutate(n.id ?? "")}
          >
            <Link
              to={(n.link ?? "/").split("?")[0]}
              search={
                Object.fromEntries(
                  new URLSearchParams((n.link ?? "").split("?")[1] ?? ""),
                ) as never
              }
              className="flex flex-col items-start"
            >
              <span className="font-medium">{n.title}</span>
              {n.body && (
                <span className="line-clamp-2 text-xs text-muted-foreground">
                  {n.body}
                </span>
              )}
            </Link>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
