// /admin (spec ridisegno §2.6, prototipo `P.admin`): linguette Utenti ed Errori, note a destra.
import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router"
import { Settings, Users } from "lucide-react"

import { AgentErrorsService, AppSettingsService } from "@/client"
import {
  type AdminTab,
  adminSubtitle,
  adminTab,
  visibleUsers,
} from "@/components/Admin/adminText"
import UsersPanel, { usersQuery } from "@/components/Admin/UsersPanel"
import ErrorsPanel from "@/components/AgentErrors/ErrorsPanel"
import PageHeader from "@/components/Common/PageHeader"
import { PageLoading } from "@/components/Common/PageState"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useAuth from "@/hooks/useAuth"
import { usePendingDeletes } from "@/lib/pendingDelete"
import { K } from "@/lib/queryKeys"
import { cn } from "@/lib/utils"

type AdminSearch = { tab?: AdminTab; azione?: string }

export const Route = createFileRoute("/_layout/admin")({
  component: Admin,
  validateSearch: (s: Record<string, unknown>): AdminSearch => ({
    tab: s.tab === "utenti" || s.tab === "errori" ? s.tab : undefined,
    azione: typeof s.azione === "string" ? s.azione : undefined,
  }),
  head: () => ({ meta: [{ title: "Admin - SearchJob" }] }),
})

function Count({ n }: { n: number | null }) {
  return n === null ? null : (
    <span className="text-muted-foreground ml-1.5 font-mono">{n}</span>
  )
}

const NOTE =
  "text-foreground-secondary flex gap-3 rounded-[10px] border bg-[var(--s2)] p-3 text-[13px]"

function Admin() {
  const { tab: wanted } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const { user } = useAuth()
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  const admin = Boolean(user?.is_superuser)
  const manage = admin && Boolean(settings.data?.multi_user)
  const users = useQuery({ ...usersQuery, enabled: manage })
  const errors = useQuery({
    queryKey: [K.agentErrors, "list"],
    queryFn: () => AgentErrorsService.listAgentErrors().then((r) => r.data),
  })
  const pending = usePendingDeletes()
  if (!user || settings.isLoading) return <PageLoading />
  const tab = adminTab(manage, wanted)
  const nUsers =
    manage && users.data ? visibleUsers(users.data.data, pending).length : null
  const open = errors.data
    ? errors.data.filter((e) => e.status === "aperto").length
    : null
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title="Admin"
        subtitle={adminSubtitle(admin, nUsers, open)}
      />
      <div
        className={cn(
          "grid items-start gap-4",
          admin && "lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]",
        )}
      >
        <Tabs
          className="min-w-0"
          value={tab}
          onValueChange={(v) =>
            navigate({ search: (s) => ({ ...s, tab: v as AdminTab }) })
          }
        >
          <TabsList aria-label="Parti di Admin">
            {manage && (
              <TabsTrigger value="utenti">
                Utenti
                <Count n={nUsers} />
              </TabsTrigger>
            )}
            <TabsTrigger value="errori">
              Errori
              <Count n={open} />
            </TabsTrigger>
          </TabsList>
          {manage && (
            <TabsContent value="utenti" className="pt-4">
              <UsersPanel />
            </TabsContent>
          )}
          <TabsContent value="errori" className="pt-4">
            <ErrorsPanel />
          </TabsContent>
        </Tabs>
        {admin && (
          <aside className="flex min-w-0 flex-col gap-4">
            <div className={NOTE}>
              <Settings aria-hidden className="size-4 shrink-0" />
              <p>
                Manutenzione del database e aggiornamenti sono in{" "}
                <Link
                  to="/settings/$section"
                  params={{ section: "sistema" }}
                  className="underline"
                >
                  Impostazioni › Sistema
                </Link>
                .
              </p>
            </div>
            <div className={NOTE}>
              <Users aria-hidden className="size-4 shrink-0" />
              <p>
                Gli utenti si gestiscono solo con «Più utenti e accesso con
                password» acceso, in{" "}
                <Link
                  to="/settings/$section"
                  params={{ section: "sicurezza" }}
                  className="underline"
                >
                  Impostazioni › Sicurezza e privacy
                </Link>
                . Con un solo utente l'app si apre senza password.
              </p>
            </div>
          </aside>
        )}
      </div>
    </div>
  )
}
