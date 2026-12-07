import { createFileRoute, useNavigate } from "@tanstack/react-router"

import Box from "@/components/Box/Box"
import PageHeader from "@/components/Common/PageHeader"
import ConnectorsUse from "@/components/Connectors/ConnectorsUse"
import ConnectorsSection from "@/components/Settings/ConnectorsSection"
import MailSection from "@/components/Settings/MailSection"
import McpServerCard from "@/components/Settings/McpServerCard"
import PluginsSection from "@/components/Settings/PluginsSection"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

type Tab = "collega" | "usa"

export const Route = createFileRoute("/_layout/collegamenti")({
  component: Collegamenti,
  validateSearch: (s: Record<string, unknown>): { tab?: Tab } => ({
    tab: s.tab === "usa" ? "usa" : undefined,
  }),
  head: () => ({ meta: [{ title: "Collegamenti - SearchJob" }] }),
})

function CalendarAndPortals() {
  return (
    <Box
      id="collegamenti-portali"
      title="Calendario e portali di lavoro"
      bodyClassName="flex flex-col divide-y divide-row-divider text-sm"
    >
      <div className="p-4">
        <div className="font-medium">Calendario</div>
        <div className="text-muted-foreground">
          Colloqui e scadenze si scaricano come file .ics, da aprire con il tuo
          calendario.
        </div>
      </div>
      <div className="p-4">
        <div className="font-medium">Portali di lavoro</div>
        <div className="text-muted-foreground">
          LinkedIn e Indeed vietano l'automazione: SearchJob non invia nulla per
          conto tuo su quei siti, l'invio resta a te. Per averne gli annunci usa
          gli avvisi email, in Fonti.
        </div>
      </div>
    </Box>
  )
}

function Collegamenti() {
  const { tab } = Route.useSearch()
  const navigate = useNavigate()
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        className="mb-0"
        title="Collegamenti"
        subtitle="La posta per inviare e leggere le risposte, il calendario e i portali di lavoro."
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
        <TabsContent
          value="collega"
          className="grid items-start gap-5 pt-4 lg:grid-cols-2"
        >
          <div className="flex min-w-0 flex-col gap-5">
            <MailSection />
            <McpServerCard />
          </div>
          <div className="flex min-w-0 flex-col gap-5">
            <CalendarAndPortals />
            <ConnectorsSection />
            <PluginsSection />
          </div>
        </TabsContent>
        <TabsContent value="usa" className="pt-4">
          <ConnectorsUse />
        </TabsContent>
      </Tabs>
    </div>
  )
}
