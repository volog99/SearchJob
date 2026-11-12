import { useQuery } from "@tanstack/react-query"
import { createFileRoute, redirect } from "@tanstack/react-router"

import { AppSettingsService, type UserPublic, UsersService } from "@/client"
import AddUser from "@/components/Admin/AddUser"
import { columns, type UserTableData } from "@/components/Admin/columns"
import { DataTable } from "@/components/Common/DataTable"
import PageHeader from "@/components/Common/PageHeader"
import QueryState from "@/components/Common/QueryState"
import useAuth from "@/hooks/useAuth"
import { K } from "@/lib/queryKeys"

function getUsersQueryOptions() {
  return {
    queryFn: async () =>
      (await UsersService.readUsers({ query: { skip: 0, limit: 100 } })).data,
    queryKey: [K.users],
  }
}

export const Route = createFileRoute("/_layout/admin")({
  component: Admin,
  beforeLoad: async () => {
    const { data: user } = await UsersService.readUserMe()
    const { data: app } = await AppSettingsService.readAppSettings()
    if (!user.is_superuser || !app.multi_user) {
      // utente unico: la pagina Utenti non c'è (spec 2026-11-12)
      throw redirect({
        to: "/",
      })
    }
  },
  head: () => ({
    meta: [
      {
        title: "Utenti - SearchJob",
      },
    ],
  }),
})

function UsersTable() {
  const { user: currentUser } = useAuth()
  const users = useQuery(getUsersQueryOptions())
  const tableData: UserTableData[] = (users.data?.data ?? []).map(
    (user: UserPublic) => ({
      ...user,
      isCurrentUser: currentUser?.id === user.id,
    }),
  )
  return (
    <QueryState
      what="gli utenti"
      loading={users.isLoading}
      error={users.error}
      onRetry={() => users.refetch()}
      empty={tableData.length === 0}
      emptyTitle="Nessun utente"
      emptyDescription="Aggiungi il primo utente con «Aggiungi utente»."
    >
      <DataTable columns={columns} data={tableData} />
    </QueryState>
  )
}

function Admin() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title="Utenti"
        subtitle="Gestisci gli account e i permessi degli utenti."
        actions={<AddUser />}
      />
      <UsersTable />
    </div>
  )
}
