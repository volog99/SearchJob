// Utenti di /admin (prototipo `usersBox`): tabella, modifica e conferma in riga, modulo nuovo sotto.
import { useQuery, useQueryClient } from "@tanstack/react-query"
import type { ColumnDef } from "@tanstack/react-table"
import { Plus } from "lucide-react"
import { useState } from "react"

import { type UserPublic, UsersService } from "@/client"
import Box from "@/components/Box/Box"
import {
  DataTable,
  type DataTableFeatures,
} from "@/components/Common/DataTable"
import QueryState from "@/components/Common/QueryState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { scheduleDelete, usePendingDeletes } from "@/lib/pendingDelete"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import AddUser from "./AddUser"
import { visibleUsers } from "./adminText"
import EditUserRow from "./EditUserRow"

export const usersQuery = {
  queryKey: [K.users],
  queryFn: async () =>
    (await UsersService.readUsers({ query: { skip: 0, limit: 100 } })).data,
}

const who = (u: UserPublic) => u.full_name || u.email

export default function UsersPanel() {
  const queryClient = useQueryClient()
  const { user: me } = useAuth()
  const { showErrorToast } = useCustomToast()
  const users = useQuery(usersQuery)
  const pending = usePendingDeletes()
  const [open, setOpen] = useState<{ id: string; mode: "edit" | "delete" }>()
  const [adding, setAdding] = useState(false)
  const rows = visibleUsers(users.data?.data ?? [], pending)
  const toggle = (id: string, mode: "edit" | "delete") =>
    setOpen(open?.id === id && open.mode === mode ? undefined : { id, mode })
  const remove = (u: UserPublic) => {
    setOpen(undefined)
    scheduleDelete({
      id: u.id,
      title: `Utente eliminato: ${who(u)}`,
      run: () => UsersService.deleteUser({ path: { user_id: u.id } }),
      keepalive: { url: `/api/v1/users/${u.id}` },
      onSettled: () => queryClient.invalidateQueries(),
      onError: (e) => handleError.call(showErrorToast, e as never),
    })
  }
  const columns: ColumnDef<DataTableFeatures, UserPublic>[] = [
    {
      id: "nome",
      header: "Nome",
      cell: ({ row: { original: u } }) => (
        <div className="min-w-0 py-1">
          <div className="font-medium">
            {u.full_name || "Non indicato"}
            {u.id === me?.id && (
              <span className="font-normal text-[var(--tx3)]"> · tu</span>
            )}
          </div>
          <div className="text-[13px] text-[var(--tx3)]">{u.email}</div>
        </div>
      ),
    },
    {
      id: "ruolo",
      header: "Ruolo",
      cell: ({ row: { original: u } }) =>
        u.is_superuser ? "Amministratore" : "Utente",
    },
    {
      id: "stato",
      header: "Stato",
      cell: ({ row: { original: u } }) => (
        <Badge tone={u.is_active ? "success" : "neutral"}>
          {u.is_active ? "Attivo" : "Non attivo"}
        </Badge>
      ),
    },
    {
      id: "azioni",
      header: () => <span className="sr-only">Azioni</span>,
      cell: ({ row: { original: u } }) => (
        <div className="flex w-44 justify-end gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Modifica ${who(u)}`}
            aria-expanded={open?.id === u.id && open.mode === "edit"}
            onClick={() => toggle(u.id, "edit")}
          >
            Modifica
          </Button>
          {u.id !== me?.id && (
            <Button
              variant="ghost"
              size="sm"
              className="text-destructive"
              aria-label={`Elimina ${who(u)}`}
              aria-expanded={open?.id === u.id && open.mode === "delete"}
              onClick={() => toggle(u.id, "delete")}
            >
              Elimina
            </Button>
          )}
        </div>
      ),
    },
  ]
  const below = (u: UserPublic) => {
    if (open?.id !== u.id) return null
    if (open.mode === "edit")
      return (
        <EditUserRow
          key={u.id}
          user={u}
          self={u.id === me?.id}
          onClose={() => setOpen(undefined)}
        />
      )
    return (
      <div
        role="alertdialog"
        aria-label={`Eliminare ${who(u)}?`}
        className="grid gap-2 bg-[var(--s2)] px-4 py-3 text-sm whitespace-normal"
      >
        <p className="font-medium">Eliminare {who(u)}?</p>
        <p className="text-foreground-secondary">
          Si cancellano anche i suoi profili, annunci, candidature e documenti.
          Puoi annullare subito dopo.
        </p>
        <div className="flex gap-2">
          <Button variant="destructive" size="sm" onClick={() => remove(u)}>
            Elimina utente
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setOpen(undefined)}>
            Annulla
          </Button>
        </div>
      </div>
    )
  }
  return (
    <Box
      id="admin-utenti"
      title="Utenti"
      actions={
        !adding && (
          <Button variant="outline" size="sm" onClick={() => setAdding(true)}>
            <Plus aria-hidden />
            Aggiungi utente
          </Button>
        )
      }
    >
      <p className="px-4 py-2 text-[13px] text-[var(--tx3)]">
        {rows.length} su questo PC · ognuno con profili e dati separati
      </p>
      <QueryState
        what="gli utenti"
        loading={users.isLoading}
        error={users.error}
        onRetry={() => users.refetch()}
        empty={Boolean(users.data) && rows.length === 0}
        emptyTitle="Nessun utente"
        emptyDescription="Aggiungi il primo utente con «Aggiungi utente»."
      >
        <DataTable
          columns={columns}
          data={rows}
          rowId={(u) => u.id}
          below={below}
          pageSize={500} // tutti in vista: una rilettura non cambia pagina sotto la riga aperta
        />
      </QueryState>
      {adding && <AddUser onClose={() => setAdding(false)} />}
    </Box>
  )
}
