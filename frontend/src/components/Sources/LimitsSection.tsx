import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { AppSettingsService, type LimitsIn, type LimitsOut } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import useAuth from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { localPagesValue } from "./localPages"
import PaceFields from "./PaceFields"

type Key = keyof LimitsOut
const SWITCHES: [Key, string][] = [
  [
    "moderate_rate",
    "Ritmo moderato (una richiesta ogni pochi secondi per sito)",
  ],
  ["confirm_cost", "Conferma del costo AI (ricette, recensioni, ripiego AI)"],
  [
    "respect_robots",
    "Rispetto di robots.txt (parte spento: robots.txt resta un'informazione nella scheda della fonte)",
  ],
  [
    "blocked_list",
    "Lista dei portali che vietano la lettura (parte spenta: la accendi tu)",
  ],
]

type PagesProps = {
  value: number | undefined
  disabled: boolean
  /** `revert` rimette il valore salvato: da chiamare se il salvataggio fallisce. */
  onSave: (n: number, revert: () => void) => void
}

/** Tetto di pagine per giro: si salva all'uscita dal campo, solo se valido (0–200). */
function PagesField({
  id,
  label,
  help,
  value,
  disabled,
  onSave,
}: PagesProps & { id: string; label: string; help: string }) {
  const shown = value == null ? "" : String(value)
  const [text, setText] = useState(shown)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => setText(shown), [shown])
  const commit = () => {
    const parsed = localPagesValue(text)
    if ("error" in parsed) return setError(parsed.error)
    setError(null)
    if (parsed.value == null) return setText(shown) // vuoto: resta il valore di prima
    if (parsed.value !== value) onSave(parsed.value, () => setText(shown))
  }
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        inputMode="numeric"
        className="w-28"
        value={text}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={`${id}-aiuto`}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
      />
      {error && (
        <span role="alert" className="text-destructive">
          {error}
        </span>
      )}
      <span id={`${id}-aiuto`} className="text-muted-foreground">
        {help}
      </span>
    </div>
  )
}

/** Tetto del modello locale (spec estrazione locale §4b). */
export function LocalPagesField(props: PagesProps) {
  return (
    <PagesField
      id="limite-local-pages"
      label="Pagine lette con il modello locale a ogni giro"
      help="Vale per ogni profilo a ogni giro; le altre pagine aspettano il giro dopo (il modello sul PC occupa la scheda video). Con 0 la lettura con il modello locale è spenta."
      {...props}
    />
  )
}

/** Tetto delle pagine lette col browser (spec js-formati §4 e §6). */
export function RenderedPagesField(props: PagesProps) {
  return (
    <PagesField
      id="limite-rendered-pages"
      label="Pagine lette col browser a ogni giro"
      help="Per i siti che si riempiono solo con JavaScript. Vale per ogni profilo a ogni giro; le altre pagine aspettano il giro dopo (il browser occupa memoria e qualche secondo a pagina). Con 0 la lettura col browser è spenta."
      {...props}
    />
  )
}

/** Portali dai termini d'uso severi: nessun divieto fisso, partono spenti e ognuno ha il suo interruttore. */
export const PORTAL_RISK: Record<string, string> = {
  "linkedin.com":
    "I termini vietano la raccolta automatica; LinkedIn può limitare o chiudere l'account usato e ha fatto causa a chi raccoglieva dati. Se la raccolta usa una sessione con accesso, non usare il tuo account personale principale.",
}

function PortalSwitches({
  portals,
  open,
  disabled,
  onChange,
}: {
  portals: string[]
  open: string[]
  disabled: boolean
  onChange: (open: string[]) => void
}) {
  if (portals.length === 0) return null
  return (
    <div className="flex flex-col gap-2" data-testid="portali-delicati">
      <span className="font-medium">
        Portali con termini severi (di serie spenti)
      </span>
      {portals.map((domain) => {
        const on = open.includes(domain)
        return (
          <div key={domain} className="flex items-start gap-2">
            <Switch
              id={`portale-${domain}`}
              aria-label={`Leggi ${domain}`}
              checked={on}
              disabled={disabled}
              onCheckedChange={(next) =>
                onChange(
                  next ? [...open, domain] : open.filter((d) => d !== domain),
                )
              }
            />
            <label htmlFor={`portale-${domain}`} className="flex flex-col">
              <span>{domain}</span>
              <span className="text-muted-foreground">
                {PORTAL_RISK[domain] ??
                  "Spento di serie: i suoi termini possono vietare la lettura automatica."}
              </span>
            </label>
          </div>
        )
      })}
    </div>
  )
}

/** Impostazioni → Fonti annunci → Limiti (spec Fonti intelligenti §8). */
export default function LimitsSection() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const limits = useQuery({
    queryKey: [K.sourcesLimits],
    queryFn: () => AppSettingsService.readLimits().then((r) => r.data),
  })
  const save = useMutation({
    mutationFn: (body: LimitsIn) => AppSettingsService.putLimits({ body }),
    onSuccess: () => {
      showSuccessToast("Limiti salvati")
      queryClient.invalidateQueries({ queryKey: [K.sourcesLimits] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const savePages = (body: LimitsIn, revert: () => void) =>
    save.mutate(body, { onError: revert })
  if (!limits.data) return null
  return (
    <Card>
      <CardHeader>
        <CardTitle>Fonti annunci · Limiti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {SWITCHES.map(([key, label]) => (
          <div key={key} className="flex items-center gap-2">
            <Switch
              id={`limite-${key}`}
              aria-label={label}
              checked={Boolean(limits.data[key])}
              disabled={!user?.is_superuser || save.isPending}
              onCheckedChange={(on) => save.mutate({ [key]: on })}
            />
            <label htmlFor={`limite-${key}`}>{label}</label>
          </div>
        ))}
        <LocalPagesField
          value={limits.data.local_pages_per_run}
          disabled={!user?.is_superuser || save.isPending}
          onSave={(n, revert) => savePages({ local_pages_per_run: n }, revert)}
        />
        <RenderedPagesField
          value={limits.data.rendered_pages_per_run}
          disabled={!user?.is_superuser || save.isPending}
          onSave={(n, revert) =>
            savePages({ rendered_pages_per_run: n }, revert)
          }
        />
        <PaceFields
          value={limits.data.request_pace_seconds}
          sites={limits.data.site_pace}
          disabled={!user?.is_superuser || save.isPending}
          onSave={savePages}
        />
        <PortalSwitches
          portals={limits.data.portals ?? []}
          open={limits.data.open_portals ?? []}
          disabled={!user?.is_superuser || save.isPending}
          onChange={(open_portals) => save.mutate({ open_portals })}
        />
        {!user?.is_superuser && (
          <p className="text-muted-foreground" data-testid="solo-admin">
            Solo l'amministratore può cambiarlo.
          </p>
        )}
        <p className="text-muted-foreground">
          Sempre attivi: blocco degli indirizzi della rete di casa e limiti
          delle API.
        </p>
      </CardContent>
    </Card>
  )
}
