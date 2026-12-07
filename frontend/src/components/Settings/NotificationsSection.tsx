import { Switch } from "@/components/ui/switch"
import type { Channels } from "../Notices/browserNotices"
import { BrowserNoticesSwitch } from "./BrowserNoticesSwitch"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

// Eventi delle notifiche (spec §8.2), solo quelli che l'app emette davvero. Vuoto = tutti accesi.
export const EVENTS: [string, string][] = [
  ["sopra_soglia", "Annuncio sopra soglia"],
  ["documento", "Documento analizzato"],
  ["risposta", "Risposta di un'azienda"],
  ["colloquio", "Colloquio: invito o promemoria del giorno prima"],
  ["scadenza", "Annuncio o concorso seguito in scadenza"],
  ["obbligo", "Scadenze del sostegno al reddito"],
  ["sollecito", "Sollecito da fare"],
  ["serve_intervento", "Una candidatura ha bisogno di te"],
  ["chiave", "Chiave API non valida"],
  ["modello_muto", "Il modello AI sul PC non risponde"],
  ["ricerca_errori", "Ricerca finita con errori"],
  ["fonte_non_risponde", "Una fonte non risponde"],
  ["tetto_spesa", "Budget AI del mese all'80% o esaurito"],
  ["manutenzione", "Manutenzione del database (problemi o spazio da liberare)"],
]

const CHANNELS: [keyof Channels, string][] = [
  ["app", "In app"],
  ["sistema", "Sistema"],
  ["browser", "Browser"],
]
const FOLLOWS_ID = "notifiche-canali-nota"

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
            {CHANNELS.map(([, head]) => (
              <th key={head} className="w-20 py-1 font-normal">
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {EVENTS.map(([id, label]) => {
            const appOn = value[id]?.app ?? true
            return (
              <tr key={id} className="border-t">
                <td className="py-2">{label}</td>
                {CHANNELS.map(([channel, head]) => {
                  const follows = channel !== "app" && !appOn // ripete la notifica in app: senza, tace
                  return (
                    <td key={channel}>
                      <Switch
                        aria-label={`${label}: ${head.toLowerCase()}`}
                        aria-describedby={follows ? FOLLOWS_ID : undefined}
                        checked={!follows && (value[id]?.[channel] ?? true)}
                        disabled={disabled || follows}
                        // solo la voce toccata: il server la unisce alle altre
                        onCheckedChange={(on) =>
                          save({ notify_events: { [id]: { [channel]: on } } })
                        }
                      />
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
      <span id={FOLLOWS_ID} className="text-xs text-muted-foreground">
        «In app» è la campanella in alto. «Sistema» mostra l'avviso di Windows,
        macOS o Linux anche a browser chiuso, se SearchJob è avviato; «Browser»
        lo mostra con la pagina aperta. Sistema e browser ripetono la notifica
        in app: con «In app» spento tacciono anche loro. Fuori dall'app va solo
        il titolo, mai i dettagli. Per email arriva solo il riepilogo
        settimanale, se lo attivi qui sotto.
      </span>
      <BrowserNoticesSwitch />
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
