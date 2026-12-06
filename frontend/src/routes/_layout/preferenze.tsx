import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { type Preferences, ProfileDataService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import PageHeader from "@/components/Common/PageHeader"
import {
  NoProfile,
  PageError,
  PageLoading,
} from "@/components/Common/PageState"
import CommuteSection from "@/components/Preferences/CommuteSection"
import ContractSection from "@/components/Preferences/ContractSection"
import OtherFilters from "@/components/Preferences/OtherFilters"
import PrefsActions from "@/components/Preferences/PrefsActions"
import RolesSection from "@/components/Preferences/RolesSection"
import SalaryPlaceSection from "@/components/Preferences/SalaryPlaceSection"
import usePrefsDraft from "@/components/Preferences/usePrefsDraft"
import {
  LevelSection,
  RemoteSection,
} from "@/components/Preferences/WorkPlaceSection"
import ZoneSection from "@/components/Preferences/ZoneSection"
import { minMaxError } from "@/components/Settings/numberInput"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import { profileKey } from "@/lib/queryKeys"

const EMPTY: Preferences = {} // identità stabile: niente reset della bozza a ogni render

export const Route = createFileRoute("/_layout/preferenze")({
  component: PreferenzePage,
  head: () => ({ meta: [{ title: "Preferenze di ricerca - SearchJob" }] }),
})

function PreferenzePage() {
  const { active, isLoading, isError } = useActiveProfile()
  const id = active?.id ?? ""
  const confirm = useConfirm()
  const { data, error, refetch } = useQuery({
    queryKey: profileKey(id, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  // salvataggio automatico (piano M6): si salva da solo poco dopo l'ultima modifica;
  // niente nuova lettura dopo il salvataggio: coprirebbe ciò che si sta scrivendo
  const draft = usePrefsDraft<Preferences>({
    initial: data ?? EMPTY,
    save: (body) =>
      ProfileDataService.dataPutPreferences({ path: { profile_id: id }, body }),
  })
  const { prefs } = draft
  const set = (patch: Partial<Preferences>) => {
    const next = { ...prefs, ...patch }
    draft.set(patch, {
      blocked: Boolean(minMaxError(next.salary_min, next.salary_max)), // minimo oltre il massimo: non si salva
    })
  }
  if (isLoading) return <PageLoading />
  if (!active)
    return (
      <NoProfile
        error={isError}
        what="Con le preferenze SearchJob scarta gli annunci che non vuoi e ordina gli altri."
      />
    )
  if (error && data === undefined)
    return <PageError what="le preferenze" error={error} onRetry={refetch} /> // G1
  if (data === undefined)
    // prima i dati, poi il modulo: ciò che si scrive non viene cancellato dal caricamento
    return <PageLoading />
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        title="Preferenze di ricerca"
        subtitle="Tutto è facoltativo. Un campo vuoto significa «nessun limite»."
        className="mb-0"
        actions={
          <PrefsActions
            state={draft.state}
            dirty={draft.dirty}
            blocked={draft.blocked}
            onRetry={draft.retry}
            onDiscard={draft.discard}
            onReset={async () => {
              if (
                !(await confirm({
                  title: "Azzerare tutte le preferenze?",
                  description:
                    "La ricerca userà i ruoli dedotti dal profilo, senza limiti.",
                  confirmLabel: "Azzera tutto",
                }))
              )
                return
              draft.replace({})
            }}
          />
        }
      />
      <Link to="/profilo" className="-mt-2 text-sm text-primary touch:py-2.5">
        ← Torna al profilo
      </Link>
      <p className="border-l-[3px] border-info pl-3 text-[13px] text-foreground-secondary">
        Nessuna preferenza? Va benissimo: la ricerca usa i ruoli dedotti dal
        profilo. Le esclusioni scartano sempre l'annuncio; tutto il resto alza o
        abbassa solo il punteggio.
      </p>
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2 [&>*]:min-w-0">
        <div className="flex flex-col gap-4">
          <RolesSection prefs={prefs} set={set} />
          <ZoneSection prefs={prefs} set={set} />
          <RemoteSection prefs={prefs} set={set} />
          <CommuteSection prefs={prefs} set={set} />
        </div>
        <div className="flex flex-col gap-4">
          <ContractSection prefs={prefs} set={set} />
          <SalaryPlaceSection prefs={prefs} set={set} />
          <LevelSection prefs={prefs} set={set} />
          <Card>
            <CardHeader>
              <CardTitle>Sostegni al reddito</CardTitle>
            </CardHeader>
            <CardContent className="text-sm">
              NASpI e ADI: scadenze, convocazioni e registro delle attività sono
              nella pagina{" "}
              <Link to="/obblighi" className="underline">
                Obblighi
              </Link>
              . Restano solo su questo computer.
            </CardContent>
          </Card>
        </div>
      </div>
      <OtherFilters prefs={prefs} set={set} profileId={id} />
    </div>
  )
}
