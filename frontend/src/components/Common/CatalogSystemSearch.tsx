import { useMutation } from "@tanstack/react-query"
import { ExternalLink, Sparkles } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import {
  type CatalogItem,
  type CatalogProposal,
  CatalogService,
} from "@/client"
import { Button } from "@/components/ui/button"
import { CommandGroup, CommandItem } from "@/components/ui/command"
import useActiveProfile from "@/hooks/useActiveProfile"

// «Cerca con il sistema» in fondo al CatalogPicker (spec Selezione rapida §4): solo proposte da confermare.
export default function CatalogSystemSearch({
  type,
  q,
  onPickItem,
  onUseName,
  onAccept,
}: {
  type: string
  q: string
  onPickItem: (item: CatalogItem) => void
  onUseName: (label: string) => void
  /** Se c'è, la scheda mostra «Aggiungi alla mia libreria» e «Scarta» (connettori e plugin). */
  onAccept?: (p: CatalogProposal) => void
}) {
  const [hidden, setHidden] = useState<string[]>([])
  const deciding = useRef(false) // blocco sincrono contro il doppio clic (regola 51)
  const decide = useMutation({
    mutationFn: ({
      p,
      decision,
    }: {
      p: CatalogProposal
      decision: "accept" | "dismiss"
    }) =>
      CatalogService.decideProposal({
        path: { tipo: type, decision },
        body: { proposal: p },
      }),
    onSuccess: (_r, { p, decision }) => {
      if (decision === "accept") onAccept?.(p)
      else setHidden((h) => [...h, p.label])
    },
    onSettled: () => {
      deciding.current = false
    },
  })
  const { active } = useActiveProfile()
  const search = useMutation({
    mutationFn: () =>
      CatalogService.runSystemSearch({
        path: { tipo: type },
        body: { q, profile_id: active?.id ?? null },
      }).then((r) => r.data),
  })
  const { reset } = search
  // biome-ignore lint/correctness/useExhaustiveDependencies: nuova ricerca → risultati vecchi da togliere
  useEffect(() => reset(), [q, reset])
  const out = search.data
  return (
    <CommandGroup heading="Non trovi quello che cerchi?">
      {!out && (
        <CommandItem
          value="__sistema"
          onSelect={() => search.mutate()}
          disabled={search.isPending || !q.trim()}
        >
          <Sparkles className="size-4" aria-hidden />
          {search.isPending ? "Ricerca in corso…" : "Cerca con il sistema"}
        </CommandItem>
      )}
      {search.isError && (
        <p className="px-2 py-1 text-sm text-destructive">
          La ricerca non è riuscita: riprova più tardi.
        </p>
      )}
      {out?.message && (
        <p className="px-2 py-1 text-xs text-muted-foreground">{out.message}</p>
      )}
      {out && out.proposals?.length === 0 && (
        <p className="px-2 py-1 text-sm text-muted-foreground">
          Il sistema non ha trovato nulla.
        </p>
      )}
      {decide.isError && (
        <p className="px-2 py-1 text-sm text-destructive">
          Non riesco a salvare la scelta: riprova.
        </p>
      )}
      {out?.proposals
        ?.filter((p) => !hidden.includes(p.label))
        .map((p, i) =>
          p.item ? (
            <CommandItem
              key={`${p.item.id}-${i}`}
              value={`__proposta-${i}`}
              onSelect={() => p.item && onPickItem(p.item)}
            >
              <span className="flex flex-col">
                <span>{p.label}</span>
                {p.description && (
                  <span className="text-xs text-muted-foreground">
                    {p.description}
                  </span>
                )}
              </span>
            </CommandItem>
          ) : (
            <ProposalCard
              key={`${p.source}-${i}`}
              p={p}
              onUse={() => onUseName(p.label)}
              busy={decide.isPending}
              onDecide={
                onAccept
                  ? (decision) => {
                      if (deciding.current) return
                      deciding.current = true
                      decide.mutate({ p, decision })
                    }
                  : undefined
              }
            />
          ),
        )}
    </CommandGroup>
  )
}

function ProposalCard({
  p,
  busy = false,
  onUse,
  onDecide,
}: {
  p: CatalogProposal
  busy?: boolean
  onUse: () => void
  onDecide?: (decision: "accept" | "dismiss") => void
}) {
  const rows: [string, string | null | undefined][] = [
    ["Tipo", p.kind],
    ["Permessi", p.permissions?.join(", ")],
    ["Rischi", p.risks?.join(", ")],
    ["Licenza", p.license],
  ]
  return (
    <div className="m-1 rounded-md border p-2 text-sm">
      <p className="font-medium">{p.label}</p>
      {p.description && (
        <p className="text-xs text-muted-foreground">{p.description}</p>
      )}
      {rows
        .filter(([, v]) => v)
        .map(([k, v]) => (
          <p key={k} className="text-xs">
            <span className="text-muted-foreground">{k}: </span>
            {v}
          </p>
        ))}
      <div className="mt-1 flex flex-wrap items-center gap-2">
        {p.source && (
          <a
            href={p.source}
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-1 text-xs text-primary"
          >
            Fonte <ExternalLink className="size-3" aria-hidden />
          </a>
        )}
        {onDecide ? (
          <>
            <Button
              size="sm"
              disabled={busy}
              onClick={() => onDecide("accept")}
            >
              Aggiungi alla mia libreria
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => onDecide("dismiss")}
            >
              Scarta
            </Button>
          </>
        ) : (
          <Button size="sm" variant="outline" onClick={onUse}>
            Usa questo nome
          </Button>
        )}
      </div>
    </div>
  )
}
