// «Avvisi» nell'intestazione (spec ridisegno R2, F49, C28): un solo centro al posto di Attività, Errori e campanella.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { Bell } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import {
  AppSettingsService,
  DashboardService,
  NotificationsService,
} from "@/client"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"
import { OPEN_NOTICES } from "@/lib/shortcuts"
import {
  browserPermission,
  type Channels,
  freshNotices,
  showBrowserNotice,
} from "./browserNotices"
import { noticesLabel, splitLink } from "./links"
import { EMPTY_NOTICES, NoticesPanel } from "./NoticesPanel"

export default function NoticesButton() {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const show = () => setOpen(true) // dal comando «Avvisi» della palette
    window.addEventListener(OPEN_NOTICES, show)
    return () => window.removeEventListener(OPEN_NOTICES, show)
  }, [])
  const notices = useQuery({
    queryKey: [K.notices, id],
    queryFn: () =>
      DashboardService.readAvvisi({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
    refetchInterval: 60000,
    meta: { errorToast: false }, // il pulsante resta usabile, senza numeri
  })
  // notifiche del browser (T5): solo con il permesso dato in Impostazioni › Notifiche e la pagina aperta
  const granted = browserPermission() === "granted"
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
    enabled: granted,
    meta: { errorToast: false },
  })
  const events = settings.data?.notify_events as
    | Record<string, Channels>
    | undefined
  const navigate = useNavigate()
  const seen = useRef({ id, primed: false, ids: new Set<string>() })
  useEffect(() => {
    const items = notices.data?.notizie
    // senza permesso o impostazioni non ancora lette nulla si segna come visto: i canali spenti non si vedono ancora
    if (!items || !granted || !settings.data) return
    if (seen.current.id !== id)
      seen.current = { id, primed: false, ids: new Set() } // altro profilo: niente arretrati
    const state = seen.current
    const fresh = freshNotices(items, state.ids, state.primed, events)
    state.primed = true
    for (const n of fresh)
      showBrowserNotice(n, (link) => {
        const { to, search } = splitLink(link)
        navigate({ to, search } as never)
      })
  }, [notices.data, id, events, granted, settings.data, navigate])
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: [K.notices, id] }),
      queryClient.invalidateQueries({ queryKey: [K.notifications, id] }),
    ])
  const read = useMutation({
    mutationFn: (nid: string) =>
      NotificationsService.markRead({ path: { notification_id: nid } }),
    onSettled: refresh,
  })
  const readAll = useMutation({
    mutationFn: () =>
      NotificationsService.markAllRead({ path: { profile_id: id } }),
    onSettled: refresh,
  })
  const data = notices.data ?? EMPTY_NOTICES
  const todo = data.da_fare.length
  const unread = data.non_lette
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          aria-label={noticesLabel(todo, unread)}
          aria-haspopup="dialog"
          className="gap-1.5 px-2"
        >
          <Bell className="size-4" aria-hidden="true" />
          <span className="max-lg:hidden">Avvisi</span>
          {todo > 0 && (
            <span
              data-testid="avvisi-da-fare"
              className="text-destructive font-mono text-xs"
              title={`${todo} da fare tu`}
            >
              {todo}
            </span>
          )}
          {unread > 0 && (
            <span
              data-testid="avvisi-non-letti"
              className="font-mono text-xs"
              title={`${unread} notizie non lette`}
            >
              {unread}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        className="w-[420px] max-w-[calc(100vw-1rem)] p-0"
        aria-label="Avvisi"
        role="dialog"
      >
        <NoticesPanel
          data={data}
          readingAll={readAll.isPending}
          onClose={() => setOpen(false)}
          onReadAll={() => readAll.mutate()}
          onOpen={(item) => {
            setOpen(false)
            if (item.id && !item.read) read.mutate(item.id)
          }}
        />
      </PopoverContent>
    </Popover>
  )
}
