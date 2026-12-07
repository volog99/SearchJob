import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { AppSettingsService, CompaniesService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import FindTab from "@/components/Companies/FindTab"
import ManualTab from "@/components/Companies/ManualTab"
import ToSendTab from "@/components/Companies/ToSendTab"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"

export const Route = createFileRoute("/_layout/aziende")({
  component: Aziende,
  head: () => ({ meta: [{ title: "Aziende - SearchJob" }] }),
})

/** Numero accanto al nome della linguetta (come nel prototipo): in mono e spento. */
function Count({ n }: { n?: number }) {
  return n === undefined ? (
    <></>
  ) : (
    <span className="text-muted-foreground ml-1.5 font-mono">{n}</span>
  )
}

function Aziende() {
  const { active, isLoading, isError } = useActiveProfile()
  const [tab, setTab] = useState("trova")
  const [filter, setFilter] = useState("")
  const id = active?.id ?? ""
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  // stesse chiavi delle linguette: una sola richiesta, i numeri restano allineati
  const companies = useQuery({
    queryKey: [K.companies, id],
    queryFn: () =>
      CompaniesService.listCompanies({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  const outreach = useQuery({
    queryKey: [K.outreach, id],
    queryFn: () =>
      CompaniesService.listOutreach({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Con il profilo SearchJob trova le aziende del tuo settore vicino a casa e prepara le candidature spontanee."
      />
    )
  const mode = (settings.data?.spont_mode === "C" ? "C" : "B") as "B" | "C"
  const nFound = companies.data?.length
  const nManual = outreach.data?.filter((o) => o.status === "manual").length
  const nSend = outreach.data?.filter((o) => o.status !== "manual").length
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title="Aziende"
        subtitle={`Candidature spontanee alle aziende del tuo settore vicino a casa: al massimo ${settings.data?.spont_daily_cap ?? 15} al giorno, mai due volte in ${settings.data?.spont_recontact_months ?? 6} mesi alla stessa azienda.`}
        actions={
          tab === "trova" && (nFound ?? 0) > 0 ? (
            <Input
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filtra per nome o comune"
              aria-label="Filtra le aziende"
              className="w-56"
            />
          ) : undefined
        }
      />
      <Tabs value={tab} onValueChange={setTab} variant="underline">
        <TabsList>
          <TabsTrigger value="trova">
            Trova
            <Count n={nFound} />
          </TabsTrigger>
          <TabsTrigger value="invio">
            Da inviare
            <Count n={nSend} />
          </TabsTrigger>
          <TabsTrigger value="mano">
            Da contattare a mano
            <Count n={nManual} />
          </TabsTrigger>
        </TabsList>
        <TabsContent value="trova">
          <FindTab
            profileId={id}
            mode={mode}
            filter={filter}
            onPrepared={setTab}
          />
        </TabsContent>
        <TabsContent value="invio">
          <ToSendTab profileId={id} />
        </TabsContent>
        <TabsContent value="mano">
          <ManualTab profileId={id} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
