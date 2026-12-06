// Bacheca delle candidature (spec Bacheca §2, §4): trascina una scheda o usa «Sposta in…».
// Idee su annunci e tastiera da Georgegriff/react-dnd-kit-tailwind-shadcn-ui (MIT), vedi third_party/.
import {
  type CollisionDetection,
  DndContext,
  type DragEndEvent,
  DragOverlay,
  type DragStartEvent,
  KeyboardSensor,
  PointerSensor,
  pointerWithin,
  rectIntersection,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { CalendarClock, MailWarning, TriangleAlert } from "lucide-react"
import { useRef, useState } from "react"

import { type ApplicationOut, ApplicationsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import {
  COLUMNS,
  type ColumnId,
  canDrop,
  columnOf,
  columnTitle,
  needsConfirm,
  statusFor,
} from "./boardColumns"

type Move = { app: ApplicationOut; to: ColumnId }

/** La colonna sotto il puntatore; da tastiera (senza puntatore) quella più coperta dalla scheda. */
const columnUnder: CollisionDetection = (args) => {
  const hits = pointerWithin(args)
  return hits.length ? hits : rectIntersection(args)
}

function Card({
  app,
  onMove,
  onOpen,
  onPreview,
}: {
  app: ApplicationOut
  onMove: (to: ColumnId) => void
  onOpen: () => void
  onPreview?: () => void // «Rivedi e invia» per una candidatura in anteprima
}) {
  // l'originale resta fermo al suo posto: si muove la copia in DragOverlay, fuori dalla bacheca che scorre.
  // Con il transform sull'originale la scheda allargava la bacheca verso il bordo e l'auto-scorrimento
  // correva nel vuoto (errore 322)
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: app.id,
    data: { app },
  })
  const from = columnOf(app.status)
  return (
    <article
      ref={setNodeRef}
      className={`flex flex-col gap-1 rounded-lg border bg-background p-2 text-sm ${isDragging ? "opacity-60 shadow-lg" : ""}`}
      data-testid="scheda-candidatura"
    >
      <button
        type="button"
        className="cursor-grab text-left font-medium"
        aria-label={`Trascina ${app.title ?? "candidatura"}`}
        {...listeners}
        {...attributes}
      >
        {app.title ?? "Candidatura"}
      </button>
      <span className="text-muted-foreground">
        {app.company ?? "Azienda non indicata"}
        {app.sent_at && ` · ${formatDate(app.sent_at)}`}
      </span>
      <div className="flex flex-wrap items-center gap-1 text-muted-foreground">
        {app.kind === "spontaneous" && (
          <Badge variant="outline">Spontanea</Badge>
        )}
        {app.status === "serve_intervento" && (
          <TriangleAlert
            className="size-4 text-destructive"
            aria-label="Serve intervento"
          />
        )}
        {app.followup_draft && !app.followup_sent_at && (
          <MailWarning className="size-4" aria-label="Sollecito pronto" />
        )}
        {app.interview_at && (
          <CalendarClock className="size-4" aria-label="Colloquio fissato" />
        )}
      </div>
      <div className="flex flex-wrap gap-1">
        <label className="sr-only" htmlFor={`sposta-${app.id}`}>
          Sposta in
        </label>
        <select
          id={`sposta-${app.id}`}
          className="h-8 min-w-24 flex-1 rounded-md border bg-background px-1 text-xs"
          value=""
          onChange={(e) => e.target.value && onMove(e.target.value as ColumnId)}
        >
          <option value="">Sposta in…</option>
          {COLUMNS.filter((c) => canDrop(from, c.id)).map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
        {app.status === "anteprima" && onPreview && (
          <Button size="sm" className="h-8" onClick={onPreview}>
            Rivedi e invia
          </Button>
        )}
        <Button size="sm" variant="ghost" className="h-8" onClick={onOpen}>
          Dettagli
        </Button>
      </div>
    </article>
  )
}

function Column({
  id,
  apps,
  children,
}: {
  id: ColumnId
  apps: ApplicationOut[]
  children: React.ReactNode
}) {
  const { setNodeRef, isOver } = useDroppable({ id })
  const [open, setOpen] = useState(id !== "chiusa") // «Chiusa» compressa
  return (
    <section
      ref={setNodeRef}
      aria-label={columnTitle(id)}
      className={`flex shrink-0 flex-col gap-2 rounded-lg border p-2 ${open ? "w-60" : "w-36"} ${isOver ? "bg-accent" : "bg-muted/40"}`}
    >
      <header className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">{columnTitle(id)}</h2>
        <Badge variant="secondary">{apps.length}</Badge>
      </header>
      {!open ? (
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
          Mostra
        </Button>
      ) : apps.length ? (
        children
      ) : (
        <p className="text-xs text-muted-foreground">Nessuna candidatura</p>
      )}
    </section>
  )
}

export default function Board({
  profileId,
  apps,
  onOpen,
  onPreview,
}: {
  profileId: string
  apps: ApplicationOut[]
  onOpen: (id: string) => void
  onPreview?: (app: ApplicationOut) => void
}) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const confirm = useConfirm() // dialogo vero: fuoco, Esc, trappola (A1)
  const busy = useRef(new Set<string>()) // un cambio alla volta per scheda (regola 51)
  const key = ["applications", profileId]
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor),
  )
  const move = useMutation({
    mutationFn: ({ app, to }: Move) =>
      ApplicationsService.setStatus({
        path: { application_id: app.id },
        body: { status: statusFor(to as Exclude<ColumnId, "da_preparare">) },
      }),
    onMutate: async ({ app, to }) => {
      await queryClient.cancelQueries({ queryKey: key })
      queryClient.setQueryData<ApplicationOut[]>(key, (list) =>
        (list ?? []).map((a) =>
          a.id === app.id
            ? {
                ...a,
                status: statusFor(to as Exclude<ColumnId, "da_preparare">),
                status_manual: true,
              }
            : a,
        ),
      )
      return { previous: app.status, manual: app.status_manual }
    },
    onError: (_err, { app }, ctx) => {
      // torna al suo posto solo la scheda fallita: gli altri spostamenti in corso restano
      queryClient.setQueryData<ApplicationOut[]>(key, (list) =>
        (list ?? []).map((a) =>
          a.id === app.id
            ? {
                ...a,
                status: ctx?.previous ?? a.status,
                status_manual: ctx?.manual,
              }
            : a,
        ),
      )
      showErrorToast(
        "Cambio di stato non riuscito: la candidatura resta dov'era",
      )
    },
    onSettled: (_d, _e, { app }) => {
      busy.current.delete(app.id)
      queryClient.invalidateQueries({ queryKey: key })
    },
  })
  const request = async (app: ApplicationOut, to: ColumnId) => {
    if (!canDrop(columnOf(app.status), to) || busy.current.has(app.id)) return
    if (needsConfirm(to, columnOf(app.status))) {
      const ok = await confirm({
        title: `Spostare «${app.title ?? "candidatura"}» in ${columnTitle(to)}?`,
        description:
          columnOf(app.status) === "da_preparare"
            ? "La candidatura non risulta inviata da SearchJob: spostala solo se l'hai inviata tu (ad esempio dal portale). Parte il conto per il sollecito."
            : to === "chiusa"
              ? "Lo stato diventa «rifiutata». Puoi cambiarlo di nuovo quando vuoi."
              : "Lo stato diventa «offerta».",
        confirmLabel: "Sposta",
        destructive: false,
      })
      if (!ok || busy.current.has(app.id)) return
    }
    busy.current.add(app.id)
    move.mutate({ app, to })
  }
  const [dragged, setDragged] = useState<ApplicationOut | null>(null)
  const onDragStart = ({ active }: DragStartEvent) =>
    setDragged((active.data.current as { app?: ApplicationOut })?.app ?? null)
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    setDragged(null)
    const app = (active.data.current as { app?: ApplicationOut })?.app
    if (app && over) request(app, over.id as ColumnId)
  }
  const title = (id: string | number) =>
    apps.find((a) => a.id === id)?.title ?? "la candidatura"
  return (
    <div className="flex flex-col gap-3">
      <DndContext
        sensors={sensors}
        collisionDetection={columnUnder}
        onDragStart={onDragStart}
        onDragEnd={onDragEnd}
        onDragCancel={() => setDragged(null)}
        // fascia di auto-scorrimento orizzontale stretta (10 % per lato invece del 20 %): la bacheca scorre
        // solo quando il puntatore è proprio vicino al bordo (errori 316 e 322)
        autoScroll={{ threshold: { x: 0.1, y: 0.2 } }}
        accessibility={{
          screenReaderInstructions: {
            draggable:
              "Per spostare la candidatura premi spazio o invio, usa le frecce e premi di nuovo spazio o invio. Esc per annullare.",
          },
          announcements: {
            onDragStart: ({ active }) => `Hai preso ${title(active.id)}.`,
            onDragOver: ({ active, over }) =>
              over
                ? `${title(active.id)} è sopra la colonna ${columnTitle(over.id as ColumnId)}.`
                : `${title(active.id)} non è sopra una colonna.`,
            onDragEnd: ({ active, over }) =>
              over
                ? `${title(active.id)} lasciata nella colonna ${columnTitle(over.id as ColumnId)}.`
                : `${title(active.id)} lasciata al suo posto.`,
            onDragCancel: ({ active }) =>
              `Spostamento di ${title(active.id)} annullato.`,
          },
        }}
      >
        <div className="relative flex gap-3 overflow-x-auto pb-2">
          {COLUMNS.map((c) => {
            const list = apps.filter((a) => columnOf(a.status) === c.id)
            return (
              <Column key={c.id} id={c.id} apps={list}>
                {list.map((a) => (
                  <Card
                    key={a.id}
                    app={a}
                    onMove={(to) => request(a, to)}
                    onOpen={() => onOpen(a.id)}
                    onPreview={onPreview && (() => onPreview(a))}
                  />
                ))}
              </Column>
            )
          })}
        </div>
        <DragOverlay>
          {dragged && (
            <div className="flex cursor-grabbing flex-col gap-1 rounded-lg border bg-background p-2 text-sm shadow-lg">
              <span className="font-medium">
                {dragged.title ?? "Candidatura"}
              </span>
              <span className="text-muted-foreground">
                {dragged.company ?? "Azienda non indicata"}
              </span>
            </div>
          )}
        </DragOverlay>
      </DndContext>
    </div>
  )
}
