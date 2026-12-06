// Palette dei comandi (spec 2026-11-11 §5.1): Ctrl+K (⌘K) o «Cerca» nell'intestazione. Pagine, azioni e risultati
// della ricerca veloce (annunci, aziende, contatti del profilo attivo); tutto si usa con la sola tastiera.
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { useNavigate, useRouterState } from "@tanstack/react-router"
import {
  Bell,
  Bot,
  Briefcase,
  Building2,
  Clock,
  Contact,
  FileText,
  History,
  Keyboard,
  ListChecks,
  NotebookPen,
  Search,
  Settings,
  UserPlus,
} from "lucide-react"
import { type ReactNode, useEffect, useRef, useState } from "react"

import { QuicksearchService } from "@/client"
import { OPEN_NOTES } from "@/components/Notes/FromNotes"
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import useActiveProfile from "@/hooks/useActiveProfile"
import { useDebounced } from "@/hooks/useDebounced"
import { useFocusReturn } from "@/hooks/useFocusReturn"
import useSavedSearches from "@/hooks/useSavedSearches"
import { K } from "@/lib/queryKeys"
import { cleanPath, readRecent } from "@/lib/recentPages"
import {
  GO,
  OPEN_ACTIVITY,
  OPEN_ASSISTANT,
  OPEN_MY_ACTIONS,
  OPEN_NOTICES,
  OPEN_PALETTE,
  OPEN_SHORTCUTS,
} from "@/lib/shortcuts"
import { hitsFor, isSearching } from "./hitsFor"

/** Minuscole e senza accenti: «città» trova «Città». */
export const fold = (s: string) =>
  s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()

type Entry = { id: string; label: string; icon: ReactNode; run: () => void }

/** Caricata al primo Ctrl+K (lazy): `defaultOpen` la apre subito. */
export default function CommandPalette({
  defaultOpen = false,
}: {
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  const returnFocus = useFocusReturn(open)
  const [q, setQ] = useState("")
  const query = useDebounced(q.trim(), 150)
  const navigate = useNavigate()
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const savedSearches = useSavedSearches(id, open)
  const here = useRouterState({
    select: (s) => cleanPath(s.location.pathname),
  })

  useEffect(() => {
    const toggle = () => setOpen((o) => !o)
    window.addEventListener(OPEN_PALETTE, toggle)
    return () => window.removeEventListener(OPEN_PALETTE, toggle)
  }, [])

  const results = useQuery({
    queryKey: [K.quickSearch, id, query],
    queryFn: () =>
      QuicksearchService.quickSearch({
        path: { profile_id: id },
        query: { q: query },
      }).then((r) => r.data),
    enabled: open && Boolean(id) && query.length >= 2,
    placeholderData: keepPreviousData,
    meta: { errorToast: false }, // la palette resta usabile anche senza risultati
  })

  // l'azione parte a palette chiusa: altrimenti la chiusura toglie il fuoco al pannello appena aperto
  const pending = useRef<(() => void) | null>(null)
  const run = (fn: () => void) => () => {
    pending.current = fn
    setOpen(false)
    setQ("")
  }
  const emit = (name: string) => () =>
    window.dispatchEvent(new CustomEvent(name))
  const pages: Entry[] = Object.values(GO).map((g) => ({
    id: `pagina-${g.path}`,
    label: g.label,
    icon: <Search aria-hidden />,
    run: () => navigate({ to: g.path }),
  }))
  const actions: Entry[] = [
    ...(savedSearches.list.data ?? []).map((s) => ({
      id: `ricerca-${s.id}`,
      label: `Ricerca salvata: ${s.name}`,
      icon: <Search aria-hidden />,
      run: () => navigate({ to: "/annunci", search: s.filters as never }),
    })),
    {
      id: "avvia-ricerca",
      label: "Avvia ricerca",
      icon: <Briefcase aria-hidden />,
      run: () => navigate({ to: "/annunci", search: { avvia: true } }),
    },
    {
      id: "registro",
      label: "Registro delle attività di ricerca",
      icon: <NotebookPen aria-hidden />,
      run: () => navigate({ to: "/obblighi", hash: "registro" }),
    },
    {
      id: "nuovo-contatto",
      label: "Nuovo contatto",
      icon: <UserPlus aria-hidden />,
      run: () => navigate({ to: "/contatti", search: { nuovo: true } }),
    },
    {
      id: "appunti",
      label: "Apri gli appunti",
      icon: <NotebookPen aria-hidden />,
      run: emit(OPEN_NOTES),
    },
    {
      id: "assistente",
      label: "Apri l'assistente",
      icon: <Bot aria-hidden />,
      run: emit(OPEN_ASSISTANT),
    },
    {
      id: "mie-azioni",
      label: "Le mie azioni di oggi",
      icon: <History aria-hidden />,
      run: emit(OPEN_MY_ACTIONS),
    },
    {
      id: "avvisi",
      label: "Avvisi: da fare e notizie",
      icon: <Bell aria-hidden />,
      run: emit(OPEN_NOTICES),
    },
    {
      id: "attivita",
      label: "Attività in corso e finite",
      icon: <ListChecks aria-hidden />,
      run: emit(OPEN_ACTIVITY),
    },
    {
      id: "scorciatoie",
      label: "Scorciatoie da tastiera",
      icon: <Keyboard aria-hidden />,
      run: emit(OPEN_SHORTCUTS),
    },
  ]
  const wanted = fold(q.trim())
  const keep = (e: Entry) => !wanted || fold(e.label).includes(wanted)
  const hits = hitsFor(q, query, results.isPlaceholderData, results.data)
  // a palette vuota: le ultime pagine visitate (non quella in cui si è)
  const recent: Entry[] = wanted
    ? []
    : readRecent()
        .filter((p) => p.path !== here)
        .map((p) => ({
          id: `recente-${p.path}`,
          label: p.label,
          icon: <Clock aria-hidden />,
          run: () => navigate({ to: p.path as never }),
        }))

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        setOpen(o)
        if (!o) setQ("")
      }}
    >
      <DialogContent
        className="overflow-hidden p-0"
        showCloseButton={false}
        onCloseAutoFocus={(e) => {
          const fn = pending.current
          pending.current = null
          if (!fn) return returnFocus(e) // chiusa senza scegliere: il fuoco torna a chi l'ha aperta
          e.preventDefault() // il fuoco lo decide l'azione (pagina o pannello)
          fn()
        }}
      >
        <DialogTitle className="sr-only">Ricerca veloce</DialogTitle>
        <DialogDescription className="sr-only">
          Pagine, azioni e risultati del profilo attivo. Frecce per scegliere,
          Invio per aprire.
        </DialogDescription>
        {/* il filtro lo facciamo noi: i risultati del server non vanno ri-filtrati (accenti, prefissi) */}
        <Command shouldFilter={false} loop>
          <CommandInput
            value={q}
            onValueChange={setQ}
            placeholder="Cerca pagine, azioni, annunci, aziende, contatti…"
          />
          <CommandList>
            <CommandEmpty>
              {isSearching(q, query, results.isFetching)
                ? "Cerco…"
                : `Nessun risultato per «${q.trim()}».`}
            </CommandEmpty>
            <EntryGroup heading="Recenti" entries={recent} run={run} />
            {hits && (hits.sections ?? []).length > 0 && (
              <CommandGroup heading="Sezioni">
                {(hits.sections ?? []).map((h) => (
                  <CommandItem
                    key={`${h.id}-${h.title}`}
                    value={`sezione-${h.id}-${h.title}`}
                    onSelect={run(() => navigate({ to: h.id as never }))}
                  >
                    <Settings aria-hidden />
                    <Hit title={h.title} />
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            {hits && hits.jobs.length > 0 && (
              <CommandGroup
                heading={hits.when ? `Annunci · ${hits.when}` : "Annunci"}
              >
                {hits.jobs.map((h) => (
                  <CommandItem
                    key={h.id}
                    value={`annuncio-${h.id}`}
                    onSelect={run(() =>
                      navigate({ to: "/annunci", search: { annuncio: h.id } }),
                    )}
                  >
                    <Briefcase aria-hidden />
                    <Hit title={h.title} subtitle={h.subtitle} />
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            {hits && (hits.applications ?? []).length > 0 && (
              <CommandGroup heading={`Candidature · ${hits.when ?? ""}`}>
                {(hits.applications ?? []).map((h) => (
                  <CommandItem
                    key={h.id}
                    value={`candidatura-${h.id}`}
                    onSelect={run(() =>
                      navigate({
                        to: "/candidature",
                        search: { app: h.id } as never,
                      }),
                    )}
                  >
                    <FileText aria-hidden />
                    <Hit title={h.title} subtitle={h.subtitle} />
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            {hits && hits.companies.length > 0 && (
              <CommandGroup heading="Aziende">
                {hits.companies.map((h) => (
                  <CommandItem
                    key={h.id}
                    value={`azienda-${h.id}`}
                    onSelect={run(() => navigate({ to: "/aziende" }))}
                  >
                    <Building2 aria-hidden />
                    <Hit title={h.title} subtitle={h.subtitle} />
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            {hits && hits.contacts.length > 0 && (
              <CommandGroup heading="Contatti">
                {hits.contacts.map((h) => (
                  <CommandItem
                    key={h.id}
                    value={`contatto-${h.id}`}
                    onSelect={run(() =>
                      navigate({ to: "/contatti", search: { c: h.id } }),
                    )}
                  >
                    <Contact aria-hidden />
                    <Hit title={h.title} subtitle={h.subtitle} />
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            <EntryGroup
              heading="Pagine"
              entries={pages.filter(keep)}
              run={run}
            />
            <EntryGroup
              heading="Azioni"
              entries={actions.filter(keep)}
              run={run}
            />
          </CommandList>
          <div
            aria-hidden="true"
            className="text-muted-foreground flex h-9 items-center gap-4 border-t px-4 text-xs"
          >
            <span className="flex items-center gap-1">
              <kbd className="bg-surface-2 rounded border px-1 font-mono text-[11px]">
                ↑
              </kbd>
              <kbd className="bg-surface-2 rounded border px-1 font-mono text-[11px]">
                ↓
              </kbd>
              scegli
            </span>
            <span className="flex items-center gap-1">
              <kbd className="bg-surface-2 rounded border px-1 font-mono text-[11px]">
                Invio
              </kbd>
              apri
            </span>
            <span className="ml-auto">Prova «chiave» o «contatti»</span>
          </div>
        </Command>
      </DialogContent>
    </Dialog>
  )
}

function Hit({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <span className="flex min-w-0 flex-col">
      <span className="truncate">{title}</span>
      {subtitle && (
        <span className="truncate text-xs text-muted-foreground">
          {subtitle}
        </span>
      )}
    </span>
  )
}

function EntryGroup({
  heading,
  entries,
  run,
}: {
  heading: string
  entries: Entry[]
  run: (fn: () => void) => () => void
}) {
  if (!entries.length) return null
  return (
    <CommandGroup heading={heading}>
      {entries.map((e) => (
        <CommandItem key={e.id} value={e.id} onSelect={run(e.run)}>
          {e.icon}
          {e.label}
        </CommandItem>
      ))}
    </CommandGroup>
  )
}
