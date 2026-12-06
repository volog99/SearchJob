import { Switch } from "@/components/ui/switch"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

type Channels = { app?: boolean; email?: boolean } // email: salvata, non ancora usata dal server

// Eventi delle notifiche (spec §8.2), solo quelli che l'app emette davvero. Vuoto = tutti accesi.
const EVENTS: [string, string][] = [
  ["sopra_soglia", "Annuncio sopra soglia"],
  ["documento", "Documento analizzato"],
  ["risposta", "Risposta di un'azienda"],
  ["sollecito", "Sollecito da fare"],
  ["serve_intervento", "Una candidatura ha bisogno di te"],
  ["chiave", "Chiave API non valida"],
  ["modello_muto", "Il modello AI sul PC non risponde"],
  ["ricerca_errori", "Ricerca finita con errori"],
  ["fonte_non_risponde", "Una fonte non risponde"],
  ["tetto_spesa", "Budget AI del mese all'80% o esaurito"],
  ["manutenzione", "Manutenzione del database (problemi o spazio da liberare)"],
]

function EventTable({
  value,
  save,
  disabled,
}: {
  value: Record<string, Channels>
  save: (body: Record<string, unknown>) => void
  disabled: boolean
}) {
  return (
    <div className="flex flex-col gap-2">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-muted-foreground">
            <th className="py-1 font-normal">Evento</th>
            <th className="w-20 py-1 font-normal">In app</th>
          </tr>
        </thead>
        <tbody>
          {EVENTS.map(([id, label]) => (
            <tr key={id} className="border-t">
              <td className="py-2">{label}</td>
              <td>
                <Switch
                  aria-label={`${label}: in app`}
                  checked={value[id]?.app ?? true}
                  disabled={disabled}
                  // solo la voce toccata: il server la unisce alle altre
                  onCheckedChange={(on) =>
                    save({ notify_events: { [id]: { app: on } } })
                  }
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <span className="text-xs text-muted-foreground">
        Gli eventi accesi compaiono nella campanella in alto. Per email arriva
        solo il riepilogo settimanale, se lo attivi qui sotto.
      </span>
    </div>
  )
}

export default function NotificationsSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  const group = (name: string) => ({
    section: "notifiche" as const,
    group: name,
    admin,
    data,
    save,
  })
  return (
    <>
      <SettingsGroup {...group("Per evento")}>
        <EventTable
          value={(data?.notify_events ?? {}) as Record<string, Channels>}
          save={save}
          disabled={!admin || !data}
        />
      </SettingsGroup>
      <SettingsGroup {...group("Riepilogo settimanale")} />
      {admin && <ResetDefaults section="notifiche" />}
    </>
  )
}
