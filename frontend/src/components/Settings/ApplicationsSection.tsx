import { useQuery } from "@tanstack/react-query"

import { catalogQuery } from "@/components/Common/catalogQuery"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { AutoSendNotice, ExportNotice } from "./AutoSendNotice"
import CalendarFeedCard from "./CalendarFeedCard"
import MovedToLinks from "./MovedToLinks"
import { PrivacyNoteField } from "./PrivacyNoteField"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

/** Portali di lavoro: l'invio resta all'utente (i termini vietano l'automazione). */
function Portals({
  value,
  save,
  disabled,
}: {
  value: Record<string, boolean>
  save: (body: Record<string, unknown>) => void
  disabled: boolean
}) {
  const items = useQuery(catalogQuery("portali", "", "", 200)).data?.items
  return (
    <div className="flex flex-col gap-2 p-1">
      <span className="text-sm font-medium">Portali di lavoro</span>
      <p className="text-xs text-warning">
        I termini di questi portali vietano l'automazione: l'account rischia
        restrizioni. SearchJob prepara CV e lettera e apre la pagina; l'invio
        resta a te.
      </p>
      <div className="flex flex-wrap gap-4">
        {(items ?? []).map((p) => (
          <div key={p.id} className="flex items-center gap-2 text-sm">
            <Switch
              id={`portale-${p.id}`}
              checked={Boolean(value[p.id])}
              disabled={disabled}
              onCheckedChange={
                (on) => save({ portals: { [p.id]: on } }) // solo la voce toccata
              }
            />
            <Label htmlFor={`portale-${p.id}`}>{p.label}</Label>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function ApplicationsSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  const group = (name: string) => ({
    section: "candidature" as const,
    group: name,
    admin,
    data,
    save,
  })
  return (
    <>
      <SettingsGroup {...group("Posta")}>
        <MovedToLinks what="Gli account email per le candidature" />
      </SettingsGroup>
      <SettingsGroup
        {...group("Limiti e portali")}
        after={
          <Portals
            value={(data?.portals ?? {}) as Record<string, boolean>}
            save={save}
            disabled={!admin || !data}
          />
        }
      />
      <SettingsGroup
        {...group("Da solo")}
        after={
          <>
            <AutoSendNotice autoApply={data?.auto_apply} />
            <ExportNotice on={data?.export_after_run} />
            <PrivacyNoteField
              value={data?.privacy_note ?? ""}
              save={save}
              disabled={!admin || !data}
            />
          </>
        }
      />
      <SettingsGroup {...group("Sollecito")} />
      <SettingsGroup {...group("Calendario")}>
        <CalendarFeedCard />
      </SettingsGroup>
      <SettingsGroup {...group("Candidature spontanee")} />
      <SettingsGroup {...group("CV e lettere")} />
      <SettingsGroup {...group("Esperimenti A/B")} />
      {admin && <ResetDefaults section="candidature" />}
    </>
  )
}
