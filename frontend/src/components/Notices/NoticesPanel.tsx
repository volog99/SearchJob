// Contenuto del centro «Avvisi» (spec ridisegno R2, F49): «Da fare tu» (calcolato dal server) e «Notizie».
// Solo disegno: i dati e le azioni arrivano da fuori, così si prova con ogni elenco vuoto.
import { Link } from "@tanstack/react-router"
import { X } from "lucide-react"

import type { AvvisiOut } from "@/client"
import { Button } from "@/components/ui/button"
import { newsTime } from "@/lib/dateWords"
import { cn } from "@/lib/utils"
import { splitLink } from "./links"

export type NoticesData = Pick<AvvisiOut, "da_fare" | "notizie" | "non_lette">

export const EMPTY_NOTICES: NoticesData = {
  da_fare: [],
  notizie: [],
  non_lette: 0,
}

// il puntino dice la gravità: rosso ciò che non funziona, ambra il resto
const BROKEN = new Set(["fonte", "connettore", "errori_agenti", "chiave"])

export function NoticesPanel({
  data,
  onOpen,
  onReadAll,
  onClose,
  readingAll = false,
}: {
  data: NoticesData
  /** Un avviso o una notizia è stato scelto: chi chiama chiude il pannello e segna letta la notizia. */
  onOpen: (item: { id?: string; read?: boolean }) => void
  onReadAll: () => void
  onClose?: () => void
  readingAll?: boolean
}) {
  const todo = data.da_fare
  const unread = data.non_lette
  return (
    <div className="flex flex-col" data-testid="centro-avvisi">
      <div className="flex items-start gap-3 border-b px-4 py-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-[15px] font-semibold">Avvisi</h2>
          <p className="text-muted-foreground text-xs">
            {todo.length ? `${todo.length} da fare tu` : "niente da fare"}
            {" · "}
            {unread
              ? `${unread} ${unread === 1 ? "notizia non letta" : "notizie non lette"}`
              : "notizie tutte lette"}
          </p>
        </div>
        {onClose && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Chiudi"
            onClick={onClose}
          >
            <X aria-hidden="true" />
          </Button>
        )}
      </div>
      <div className="max-h-[calc(100vh-14rem)] overflow-y-auto">
        <h3 className="text-muted-foreground px-4 pt-3 pb-1 text-xs font-medium">
          Da fare tu ({todo.length})
        </h3>
        {todo.length === 0 ? (
          <p className="text-muted-foreground px-4 pb-3 text-sm">
            Niente da sistemare.
          </p>
        ) : (
          <ul>
            {todo.map((a) => {
              const { to, search } = splitLink(a.link)
              return (
                <li key={`${a.kind}-${a.link}-${a.title}`}>
                  <Link
                    to={to as never}
                    search={search as never}
                    onClick={() => onOpen({})}
                    className="hover:bg-surface-2 focus-visible:bg-surface-2 flex items-start gap-3 px-4 py-2 outline-none"
                  >
                    <span
                      aria-hidden="true"
                      className={cn(
                        "mt-1.5 size-2 shrink-0 rounded-full",
                        BROKEN.has(a.kind) ? "bg-destructive" : "bg-warning",
                      )}
                    />
                    <span className="flex min-w-0 flex-col gap-0.5">
                      <span className="text-sm font-medium">{a.title}</span>
                      <span className="text-muted-foreground text-xs">
                        {a.group}
                      </span>
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
        <div className="mt-1 flex items-center border-t px-4 pt-3 pb-1">
          <h3 className="text-muted-foreground text-xs font-medium">
            Notizie ({unread})
          </h3>
          <Button
            variant="ghost"
            size="sm"
            className="ml-auto"
            disabled={unread === 0 || readingAll}
            onClick={onReadAll}
          >
            Segna tutte lette
          </Button>
        </div>
        {data.notizie.length === 0 ? (
          <p className="text-muted-foreground px-4 pb-3 text-sm">
            Nessuna notizia: arrivano con i primi annunci e le prime risposte.
          </p>
        ) : (
          <ul>
            {data.notizie.map((n) => {
              const { to, search } = splitLink(n.link)
              return (
                <li key={n.id}>
                  <Link
                    to={to as never}
                    search={search as never}
                    onClick={() => onOpen({ id: n.id, read: n.read })}
                    className="hover:bg-surface-2 focus-visible:bg-surface-2 flex items-start gap-3 px-4 py-2 outline-none"
                  >
                    <span
                      aria-hidden="true"
                      className={cn(
                        "mt-1.5 size-2 shrink-0 rounded-full",
                        n.read ? "bg-transparent" : "bg-primary",
                      )}
                    />
                    <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                      <span
                        className={n.read ? "text-sm" : "text-sm font-semibold"}
                      >
                        {n.title}
                        {!n.read && (
                          <span className="sr-only"> (non letta)</span>
                        )}
                      </span>
                      {n.body && (
                        <span className="text-muted-foreground line-clamp-2 text-xs">
                          {n.body}
                        </span>
                      )}
                    </span>
                    <span className="text-muted-foreground shrink-0 font-mono text-xs">
                      {newsTime(n.created_at)}
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </div>
      <div className="flex items-center border-t px-4 py-2">
        <span className="text-muted-foreground text-xs">
          Quali eventi avvisano
        </span>
        <Button variant="ghost" size="sm" className="ml-auto" asChild>
          <Link
            to="/settings/$section"
            params={{ section: "notifiche" }}
            onClick={() => onOpen({})}
          >
            Impostazioni › Notifiche
          </Link>
        </Button>
      </div>
    </div>
  )
}
