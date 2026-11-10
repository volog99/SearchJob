import { useQuery } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useState } from "react"

import { ContactsService } from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import AddContactDialog from "@/components/Contacts/AddContactDialog"
import ContactFilters, {
  type ContactFilter,
} from "@/components/Contacts/ContactFilters"
import ContactSheet from "@/components/Contacts/ContactSheet"
import ContactsTable from "@/components/Contacts/ContactsTable"
import MergeProposals from "@/components/Contacts/MergeProposals"
import useActiveProfile from "@/hooks/useActiveProfile"

const KINDS: ContactFilter[] = [
  "candidato",
  "risposta",
  "solo_annuncio",
  "non_contattare",
  "promemoria",
]
type ContattiSearch = { c?: string; filter?: ContactFilter }

export const Route = createFileRoute("/_layout/contatti")({
  component: Contatti,
  validateSearch: (search: Record<string, unknown>): ContattiSearch => ({
    c: typeof search.c === "string" ? search.c : undefined,
    filter: KINDS.includes(search.filter as ContactFilter)
      ? (search.filter as ContactFilter)
      : undefined,
  }),
  head: () => ({ meta: [{ title: "Contatti - SearchJob" }] }),
})

function Contatti() {
  const { active, isLoading, isError } = useActiveProfile()
  const { filter, c } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const [q, setQ] = useState("")
  const id = active?.id ?? ""
  const rows = useQuery({
    queryKey: ["contacts", id, q, filter],
    queryFn: () =>
      ContactsService.listContacts({
        path: { profile_id: id },
        query: { q: q || undefined, filter },
      }).then((r) => r.data),
    enabled: Boolean(id),
  })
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
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Contatti</h1>
          <p className="text-muted-foreground">
            Referenti di annunci e aziende, con storico e promemoria. Restano
            sul tuo computer.
          </p>
        </div>
        <AddContactDialog profileId={id} />
      </div>
      <ContactFilters
        q={q}
        filter={filter}
        onQ={setQ}
        onFilter={(f) => navigate({ search: (s) => ({ ...s, filter: f }) })}
      />
      <MergeProposals profileId={id} />
      <ContactsTable
        rows={rows.data ?? []}
        onOpen={(open) => navigate({ search: (s) => ({ ...s, c: open }) })}
      />
      <ContactSheet
        contactId={c}
        onClose={() => navigate({ search: (s) => ({ ...s, c: undefined }) })}
      />
    </div>
  )
}
