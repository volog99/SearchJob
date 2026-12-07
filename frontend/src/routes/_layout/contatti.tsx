import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useCallback, useRef, useState } from "react"

import { ContactsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import AddContactDialog from "@/components/Contacts/AddContactDialog"
import ContactFilters, {
  type ContactFilter,
} from "@/components/Contacts/ContactFilters"
import ContactSheet from "@/components/Contacts/ContactSheet"
import ContactsTable from "@/components/Contacts/ContactsTable"
import { nextAfterRemoval, SPLIT_FROM } from "@/components/Contacts/contactRows"
import LinkedInNetwork from "@/components/Contacts/LinkedInNetwork"
import MergeProposals from "@/components/Contacts/MergeProposals"
import useActiveProfile from "@/hooks/useActiveProfile"
import useCustomToast from "@/hooks/useCustomToast"
import { useDebounced } from "@/hooks/useDebounced"
import { useWidthBelow } from "@/hooks/useMobile"
import { K } from "@/lib/queryKeys"

const KINDS: ContactFilter[] = [
  "candidato",
  "risposta",
  "solo_annuncio",
  "non_contattare",
  "promemoria",
]
type ContattiSearch = {
  c?: string
  filter?: ContactFilter
  nuovo?: boolean
  rete?: boolean // mostra anche la rete LinkedIn importata (di serie nascosta)
}

export const Route = createFileRoute("/_layout/contatti")({
  component: Contatti,
  validateSearch: (search: Record<string, unknown>): ContattiSearch => ({
    c: typeof search.c === "string" ? search.c : undefined,
    nuovo: search.nuovo === true || search.nuovo === "true" ? true : undefined, // dalla palette
    rete: search.rete === true || search.rete === "true" ? true : undefined,
    filter: KINDS.includes(search.filter as ContactFilter)
      ? (search.filter as ContactFilter)
      : undefined,
  }),
  head: () => ({ meta: [{ title: "Contatti - SearchJob" }] }),
})

function Contatti() {
  const { active, isLoading, isError } = useActiveProfile()
  const { filter, c, nuovo, rete } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const [q, setQ] = useState("")
  const [dirty, setDirty] = useState(false) // campi della scheda modificati e non salvati
  const confirm = useConfirm()
  const { showSuccessToast } = useCustomToast()
  const split = !useWidthBelow(SPLIT_FROM) // due colonne: elenco e scheda affiancati (prototipo)
  const id = active?.id ?? ""
  const query = useDebounced(q) // una richiesta per pausa, non per tasto (P5)
  const rows = useQuery({
    queryKey: [K.contacts, id, query, filter, Boolean(rete)],
    queryFn: () =>
      ContactsService.listContacts({
        path: { profile_id: id },
        query: { q: query || undefined, filter, rete_linkedin: Boolean(rete) },
      }).then((r) => r.data),
    enabled: Boolean(id),
    placeholderData: keepPreviousData, // i risultati di prima restano a schermo
  })
  // a due colonne la scheda è sempre aperta: senza scelta, la prima dell'elenco
  // se `c` indica un contatto che il filtro o la ricerca escludono, si mostra il primo dell'elenco
  const listed = rows.data ?? []
  const fromList = split
    ? c && listed.some((r) => r.id === c)
      ? c
      : listed[0]?.id
    : c
  // il contatto con modifiche non salvate resta aperto anche se un filtro lo toglie dall'elenco: la scheda non
  // cambia da sola sotto le mani, e per passare a un altro il clic chiede conferma (R10a)
  const [editingId, setEditingId] = useState<string>()
  const shown = split && dirty && editingId ? editingId : fromList
  // identità stabile (la scheda la usa in un effetto): il contatto «sporco» è quello mostrato in quel momento
  const shownRef = useRef(shown)
  shownRef.current = shown
  const onDirty = useCallback((d: boolean) => {
    setDirty(d)
    setEditingId(d ? shownRef.current : undefined)
  }, [])
  // a due colonne la scheda non passa dal pannello: un'altra riga con campi non salvati chiede prima (G10)
  const openRow = async (open: string) => {
    if (
      split &&
      dirty &&
      open !== shown &&
      !(await confirm({
        title: "Uscire con modifiche non salvate?",
        description: "Le modifiche ai campi del contatto andranno perse.",
        confirmLabel: "Esci senza salvare",
      }))
    )
      return
    onDirty(false) // scelto «Esci senza salvare»: si lascia il contatto fissato per la modifica
    navigate({ search: (s) => ({ ...s, c: open }) })
  }
  // dopo l'eliminazione si mostra in modo esplicito il contatto successivo e si dice quale
  const afterDelete = () => {
    const next = nextAfterRemoval(listed, shown)
    navigate({ search: (s) => ({ ...s, c: next?.id }) })
    if (next) showSuccessToast(`Ora vedi ${next.title}`)
  }
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="I contatti raccolgono i referenti di annunci e aziende, con storico e promemoria."
      />
    )
  return (
    <div className="flex flex-col gap-6" data-testid="contatti">
      <PageHeader
        className="mb-0"
        title="Contatti"
        subtitle="Referenti di annunci e aziende, con storico e promemoria. Restano sul tuo computer."
        actions={
          <AddContactDialog
            profileId={id}
            startOpen={nuovo}
            onOpened={() =>
              navigate({
                search: (s) => ({ ...s, nuovo: undefined }),
                replace: true,
              })
            }
          />
        }
      />
      <ContactFilters
        q={q}
        filter={filter}
        onQ={setQ}
        onFilter={(f) => navigate({ search: (s) => ({ ...s, filter: f }) })}
      />
      <LinkedInNetwork
        profileId={id}
        shown={Boolean(rete)}
        empty={rows.isSuccess && listed.length === 0 && !query && !filter}
        onShow={(on) =>
          navigate({ search: (s) => ({ ...s, rete: on || undefined }) })
        }
      />
      <MergeProposals profileId={id} />
      <QueryState
        what="i contatti"
        loading={rows.isLoading}
        error={rows.error}
        onRetry={() => rows.refetch()}
      >
        <div
          className={
            split ? "grid grid-cols-[minmax(0,5fr)_minmax(0,4fr)] gap-4" : ""
          }
        >
          <ContactsTable
            rows={rows.data ?? []}
            query={query}
            compact={split}
            selectedId={shown}
            onOpen={openRow}
          />
          {split && ((rows.data ?? []).length > 0 || dirty) && (
            <ContactSheet
              inline
              contactId={shown}
              onDirtyChange={onDirty}
              onClose={afterDelete}
            />
          )}
        </div>
      </QueryState>
      {!split && (
        <ContactSheet
          contactId={c}
          onClose={() => navigate({ search: (s) => ({ ...s, c: undefined }) })}
        />
      )}
    </div>
  )
}
