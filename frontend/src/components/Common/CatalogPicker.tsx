import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { Check, ChevronsUpDown, Plus, X } from "lucide-react"
import { useEffect, useState } from "react"

import type { CatalogItem, CatalogProposal } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Command,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Skeleton } from "@/components/ui/skeleton"
import CatalogIcon from "./CatalogIcon"
import CatalogSystemSearch from "./CatalogSystemSearch"
import { catalogQuery } from "./catalogQuery"
import { type CatalogValue, highlightValue } from "./catalogValue"

// Selettore unico della selezione rapida (spec Selezione rapida §2): cerca nei cataloghi del backend.
type Props = {
  /** Tipo di catalogo (`/catalog/{tipo}`); `null` = solo valori scritti a mano. */
  type: string | null
  value: CatalogValue[]
  onChange: (values: CatalogValue[], item?: CatalogItem) => void
  id?: string
  multiple?: boolean
  allowCustom?: boolean
  systemSearch?: boolean
  placeholder?: string
  provider?: string
  disabled?: boolean
  /** Proposte di «Cerca con il sistema» accettate («Aggiungi alla mia libreria»). */
  onAcceptProposal?: (p: CatalogProposal) => void
  /** Testo quando il catalogo è vuoto (es. «Nessun plugin in libreria»). */
  emptyText?: string
}

const MAX_PILLS = 5
const fold = (s: string) =>
  s
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .trim()

function useDebounced(text: string, ms = 200) {
  const [out, setOut] = useState(text)
  useEffect(() => {
    const t = setTimeout(() => setOut(text), ms)
    return () => clearTimeout(t)
  }, [text, ms])
  return out
}

function byGroup(items: CatalogItem[]) {
  const groups = new Map<string, CatalogItem[]>()
  for (const it of items) {
    const key = it.group ?? ""
    groups.set(key, [...(groups.get(key) ?? []), it])
  }
  return [...groups.entries()]
}

export default function CatalogPicker({
  type,
  value,
  onChange,
  id,
  multiple = false,
  allowCustom = true,
  systemSearch = false,
  placeholder = "Scegli o scrivi…",
  provider,
  disabled,
  onAcceptProposal,
  emptyText = "Elenco non disponibile: scrivi il valore",
}: Props) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [showAll, setShowAll] = useState(false)
  const q = useDebounced(text)
  const list = useQuery({
    ...catalogQuery(type ?? "", q, provider ?? ""),
    enabled: open && type !== null,
    // l'elenco vecchio resta finché arriva il nuovo: «Cerca con il sistema» non si smonta e non perde le proposte
    placeholderData: keepPreviousData,
  })
  const items = list.data?.items ?? []
  const isSelected = (label: string, itemId: string | null) =>
    value.some(
      (v) => (itemId && v.id === itemId) || fold(v.label) === fold(label),
    )

  function pick(next: CatalogValue, item?: CatalogItem) {
    if (!multiple) {
      onChange([next], item)
      setOpen(false)
    } else if (isSelected(next.label, next.id)) {
      onChange(
        value.filter((v) => fold(v.label) !== fold(next.label)),
        item,
      )
    } else {
      onChange([...value, next], item)
    }
    setText("")
  }
  const remove = (label: string) =>
    onChange(value.filter((v) => v.label !== label))

  const typed = text.trim()
  const canCustom =
    allowCustom && typed && !items.some((i) => fold(i.label) === fold(typed))
  // Voce evidenziata guidata da noi: con la ricerca sul server cmdk la perde all'arrivo dei risultati
  // e Invio non sceglieva nulla (o il testo scritto al posto del comune).
  const [active, setActive] = useState("")
  const stale = list.isPlaceholderData || q !== text
  const ids = items.map((i) => i.id).join("\n")
  useEffect(() => {
    setActive(highlightValue(ids ? ids.split("\n") : [], !!canCustom, stale))
  }, [ids, canCustom, stale])
  // Invio mentre l'elenco si aggiorna: si ricorda e vale appena arrivano i risultati (prima andava perso)
  const [pendingEnter, setPendingEnter] = useState(false)
  useEffect(() => {
    if (!pendingEnter || stale) return
    setPendingEnter(false)
    const first = items[0]
    if (first) pick({ id: first.id, label: first.label }, first)
    else if (canCustom) pick({ id: null, label: typed, custom: true })
  })
  const noList = type === null || (list.isSuccess && !q && items.length === 0)
  const pills = showAll ? value : value.slice(0, MAX_PILLS)

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button
            id={id}
            type="button"
            variant="outline"
            role="combobox"
            aria-expanded={open}
            disabled={disabled}
            className="w-full min-w-0 justify-between font-normal"
          >
            <span className="min-w-0 truncate">
              {!multiple && value[0] ? (
                value[0].label
              ) : (
                <span className="text-muted-foreground">{placeholder}</span>
              )}
            </span>
            <ChevronsUpDown className="size-4 opacity-50" aria-hidden />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-(--radix-popover-trigger-width) min-w-72 p-0">
          <Command
            label="Cerca"
            shouldFilter={false}
            value={active}
            onValueChange={setActive}
            onKeyDown={(e) => {
              if (e.key !== "Enter" || (!stale && active)) return
              e.preventDefault() // cmdk non sceglie: lo fa l'effetto qui sopra a risultati arrivati
              if (text.trim()) setPendingEnter(true)
            }}
          >
            <CommandInput
              value={text}
              onValueChange={(v) => {
                setText(v)
                setPendingEnter(false) // si sta ancora scrivendo
              }}
              placeholder="Cerca…"
              aria-label="Cerca"
            />
            <CommandList>
              {list.isFetching && !list.data && (
                <div
                  className="space-y-2 p-2"
                  role="status"
                  aria-label="Caricamento"
                >
                  <Skeleton className="h-6 w-full" />
                  <Skeleton className="h-6 w-2/3" />
                </div>
              )}
              {list.isError && (
                <div className="flex items-center gap-2 p-2 text-sm">
                  Non riesco a leggere l'elenco.
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => list.refetch()}
                  >
                    Riprova
                  </Button>
                </div>
              )}
              {noList && !typed && (
                <p className="p-2 text-sm text-muted-foreground">{emptyText}</p>
              )}
              {list.isSuccess && q && items.length === 0 && !canCustom && (
                <p className="p-2 text-sm text-muted-foreground">
                  Nessuna voce trovata
                </p>
              )}
              {canCustom && (
                <CommandGroup>
                  <CommandItem
                    value="__custom"
                    onSelect={() =>
                      pick({ id: null, label: typed, custom: true })
                    }
                  >
                    <Plus className="size-4" aria-hidden />
                    Usa «{typed}» come valore tuo
                  </CommandItem>
                </CommandGroup>
              )}
              {byGroup(items).map(([group, groupItems]) => (
                <CommandGroup key={group} heading={group || undefined}>
                  {groupItems.map((it) => (
                    <CommandItem
                      key={it.id}
                      value={it.id}
                      onSelect={() => pick({ id: it.id, label: it.label }, it)}
                    >
                      <CatalogIcon name={it.icon} />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <span className="flex items-center gap-1">
                          {it.label}
                          {it.tags?.map((t) => (
                            <Badge key={t} variant="secondary">
                              {t}
                            </Badge>
                          ))}
                        </span>
                        {it.description && (
                          <span className="truncate text-xs text-muted-foreground">
                            {it.description}
                          </span>
                        )}
                      </span>
                      {isSelected(it.label, it.id) && (
                        <Check className="size-4" aria-label="Scelto" />
                      )}
                    </CommandItem>
                  ))}
                </CommandGroup>
              ))}
              {systemSearch && type && list.data?.system_search && (
                <CatalogSystemSearch
                  type={type}
                  q={typed}
                  onPickItem={(it) => pick({ id: it.id, label: it.label }, it)}
                  onUseName={(label) => pick({ id: null, label, custom: true })}
                  onAccept={
                    onAcceptProposal &&
                    ((p) => {
                      setOpen(false)
                      onAcceptProposal(p)
                    })
                  }
                />
              )}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
      {multiple && value.length > 0 && (
        <ul className="flex min-w-0 flex-wrap gap-1" aria-label="Scelti">
          {pills.map((v) => (
            <li key={v.label} className="min-w-0 max-w-full">
              <Badge
                variant="secondary"
                className="h-auto max-w-full shrink gap-1 whitespace-normal text-left touch:min-h-10 touch:py-0 touch:pr-0"
              >
                <span className="min-w-0 break-words">{v.label}</span>
                {v.custom && (
                  <span className="text-xs opacity-70">personalizzato</span>
                )}
                <button
                  type="button"
                  aria-label={`Rimuovi ${v.label}`}
                  className="flex shrink-0 items-center justify-center rounded-full touch:size-10"
                  onClick={() => remove(v.label)}
                  disabled={disabled}
                >
                  <X className="size-3" aria-hidden />
                </button>
              </Badge>
            </li>
          ))}
          {value.length > MAX_PILLS && (
            <li>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setShowAll(!showAll)}
              >
                {showAll ? "Mostra meno" : `+${value.length - MAX_PILLS}`}
              </Button>
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
