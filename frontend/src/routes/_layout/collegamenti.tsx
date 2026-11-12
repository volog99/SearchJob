import { createFileRoute, useNavigate } from "@tanstack/react-router"

import PageHeader from "@/components/Common/PageHeader"
import ConnectorsUse from "@/components/Connectors/ConnectorsUse"
import ConnectorsSection from "@/components/Settings/ConnectorsSection"
import MailSection from "@/components/Settings/MailSection"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

type Tab = "collega" | "usa"

// Pagina unica «Collegamenti» (spec Fase 10 §10.3): email, servizi, strumenti AI e plugin in un posto solo.
export const Route = createFileRoute("/_layout/collegamenti")({
  component: Collegamenti,
  validateSearch: (s: Record<string, unknown>): { tab?: Tab } => ({
    tab: s.tab === "usa" ? "usa" : undefined,
  }),
  head: () => ({ meta: [{ title: "Collegamenti - SearchJob" }] }),
})

function Collegamenti() {
  const { tab } = Route.useSearch()
  const navigate = useNavigate()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title="Collegamenti"
        subtitle="Posta elettronica, ricerca web, siti di lavoro, strumenti AI e plugin: tutto quello che SearchJob usa, in un posto solo."
      />
      <Tabs
        variant="underline"
        value={tab ?? "collega"}
        onValueChange={(v) =>
          navigate({
            to: "/collegamenti",
            search: { tab: v === "usa" ? "usa" : undefined },
          })
        }
      >
        <TabsList>
          <TabsTrigger value="collega">Collegati e aggiungi</TabsTrigger>
          <TabsTrigger value="usa">Usa (strumenti AI)</TabsTrigger>
        </TabsList>
        <TabsContent value="collega" className="flex flex-col gap-6 pt-4">
          <MailSection />
          <ConnectorsSection />
        </TabsContent>
        <TabsContent value="usa" className="pt-4">
          <ConnectorsUse />
        </TabsContent>
      </Tabs>
    </div>
  )
}
