import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import { AiService, AppSettingsService, DashboardService } from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import DashboardView from "@/components/Dashboard/DashboardView"
import { useActiveTasks } from "@/components/Tasks/useActiveTasks"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import useSavedSearches from "@/hooks/useSavedSearches"
import { K } from "@/lib/queryKeys"
import { DEFAULT_VOTE_THRESHOLD } from "@/lib/vote"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  head: () => ({ meta: [{ title: "Pannello - SearchJob" }] }),
})

const KEY = "searchjob.dashboard"

function load(): { days: number; pertinent: boolean } {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}")
    return {
      days: typeof saved.days === "number" ? saved.days : 30,
      pertinent: Boolean(saved.pertinent),
    }
  } catch {
    return { days: 30, pertinent: false } // archivio del browser non disponibile: predefiniti
  }
}

function save(value: { days: number; pertinent: boolean }) {
  try {
    localStorage.setItem(KEY, JSON.stringify(value))
  } catch {
    // preferenza solo locale: se non si può salvare, si continua
  }
}

function Dashboard() {
  const { active, isLoading, isError } = useActiveProfile()
  const { user } = useAuth()
  const { running } = useActiveTasks()
  const [prefs, setPrefs] = useState(load)
  const update = (patch: Partial<typeof prefs>) => {
    const next = { ...prefs, ...patch }
    setPrefs(next)
    save(next)
  }
  const id = active?.id ?? ""
  const saved = useSavedSearches(id)
  const data = useQuery({
    queryKey: [K.dashboard, id, prefs.days, prefs.pertinent],
    queryFn: () =>
      DashboardService.readDashboard({
        query: {
          profile_id: id,
          days: prefs.days,
          pertinent_only: prefs.pertinent,
        },
      }).then((r) => r.data),
    enabled: Boolean(id),
    meta: { errorToast: false }, // l'errore si vede nella pagina, con «Riprova»
  })
  const agenda = useQuery({
    queryKey: [K.agenda, id],
    queryFn: () =>
      DashboardService.readAgenda({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
    refetchInterval: 60_000,
    meta: { errorToast: false }, // l'agenda è un di più: se manca, il Pannello resta com'è
  })
  const spend = useQuery({
    queryKey: [K.aiSpend], // la stessa della barra di stato: una sola richiesta
    queryFn: () => AiService.readSpend().then((r) => r.data),
    meta: { errorToast: false },
  })
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        testId="dashboard-senza-profilo"
        error={isError}
        what="Il Pannello si riempie con annunci e candidature."
      />
    )
  return (
    <DashboardView
      data={data.data}
      loading={data.isPending}
      error={data.error}
      onRetry={() => data.refetch()}
      days={prefs.days}
      onDays={(days) => update({ days })}
      pertinent={prefs.pertinent}
      onPertinent={(pertinent) => update({ pertinent })}
      tasks={running}
      admin={Boolean(user?.is_superuser)}
      saved={saved.list.data}
      profileId={id}
      agenda={agenda.data}
      spend={spend.data}
      thresholdVote={settings.data?.score_threshold ?? DEFAULT_VOTE_THRESHOLD}
    />
  )
}
