import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { AppSettingsService } from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import FindTab from "@/components/Companies/FindTab"
import ManualTab from "@/components/Companies/ManualTab"
import ToSendTab from "@/components/Companies/ToSendTab"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/aziende")({
  component: Aziende,
  head: () => ({ meta: [{ title: "Aziende - SearchJob" }] }),
})

function Aziende() {
  const { active, isLoading, isError } = useActiveProfile()
  const [tab, setTab] = useState("trova")
  const settings = useQuery({
    queryKey: ["app-settings"],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Con il profilo SearchJob trova le aziende del tuo settore vicino a casa e prepara le candidature spontanee."
      />
    )
  const id = active.id ?? ""
  const mode = (settings.data?.spont_mode === "C" ? "C" : "B") as "B" | "C"
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">Aziende</h1>
        <p className="text-muted-foreground">
          Candidature spontanee alle aziende del tuo settore vicino a casa: al
          massimo {settings.data?.spont_daily_cap ?? 15} al giorno, mai due
          volte in {settings.data?.spont_recontact_months ?? 6} mesi alla stessa
          azienda.
        </p>
      </div>
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="trova">Trova</TabsTrigger>
          <TabsTrigger value="invio">Da inviare</TabsTrigger>
          <TabsTrigger value="mano">Da contattare a mano</TabsTrigger>
        </TabsList>
        <TabsContent value="trova">
          <FindTab
            profileId={id}
            mode={mode}
            onPrepared={() => setTab("invio")}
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
