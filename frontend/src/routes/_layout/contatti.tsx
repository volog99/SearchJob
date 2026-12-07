import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useState } from "react"

import { ContactsService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import QueryState from "@/components/Common/QueryState"
import AddContactDialog from "@/components/Contacts/AddContactDialog"
import ContactFilters, {
  type ContactFilter,
} from "@/components/Contacts/ContactFilters"
import ContactSheet from "@/components/Contacts/ContactSheet"
import ContactsTable from "@/components/Contacts/ContactsTable"
import { SPLIT_FROM } from "@/components/Contacts/contactRows"
import MergeProposals from "@/components/Contacts/MergeProposals"
import useActiveProfile from "@/hooks/useActiveProfile"
import { useWidthBelow } from "@/hooks/useMobile"
import { useDebounced } from "@/hooks/useDebounced"
import { K } from "@/lib/queryKeys"

const KINDS: ContactFilter[] = [
  "candidato",
  "risposta",
  "solo_annuncio",
  "non_contattare",
  "promemoria",
]
type ContattiSearch = { c?: string; filter?: ContactFilter; nuovo?: boolean }

export const Route = createFileRoute("/_layout/contatti")({
  component: Contatti,
  validateSearch: (search: Record<string, unknown>): ContattiSearch => ({
    c: typeof search.c === "string" ? search.c : undefined,
    nuovo: search.nuovo === true || search.nuovo === "true" ? true : undefined, // dalla palette
    filter: KINDS.includes(search.filter as ContactFilter)
      ? (search.filter as ContactFilter)
      : undefined,
  }),
  head: () => ({ meta: [{ title: "Contatti - SearchJob" }] }),
})

function Contatti() {
  const { active, isLoading, isError } = useActiveProfile()
  const { filter, c, nuovo } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const [q, setQ] = useState("")
  const split = !useWidthBelow(SPLIT_FROM) // due colonne: elenco e scheda affiancati (prototipo)
  const id = active?.id ?? ""
  const query = useDebounced(q) // una richiesta per pausa, non per tasto (P5)
  const rows = useQuery({
    queryKey: [K.contacts, id, query, filter],
    queryFn: () =>
      ContactsService.listContacts({
        path: { profile_id: id },
        query: { q: query || undefined, filter },
      }).then((r) => r.data),
    enabled: Boolean(id),
    placeholderData: keepPreviousData, // i risultati di prima restano a schermo
  })
  // a due colonne la scheda è sempre aperta: senza scelta, la prima dell'elenco
  const shown = split ? (c ?? rows.data?.[0]?.id) : c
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
            onOpen={(open) => navigate({ search: (s) => ({ ...s, c: open }) })}
          />
          {split && (rows.data ?? []).length > 0 && (
            <ContactSheet
              inline
              contactId={shown}
              onClose={() =>
                navigate({ search: (s) => ({ ...s, c: undefined }) })
              }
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
