import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { useEffect, useState } from "react"

import { AppSettingsService, type LimitsIn, type LimitsOut } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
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
  ["respect_robots", "Rispetto di robots.txt e dei termini dei siti"],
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

/** Impostazioni → Fonti annunci → Limiti (spec Fonti intelligenti §8). */
export default function LimitsSection() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [pending, setPending] = useState<{ body: LimitsIn; warning: string }>()
  const limits = useQuery({
    queryKey: [K.sourcesLimits],
    queryFn: () => AppSettingsService.readLimits().then((r) => r.data),
  })
  const save = useMutation({
    mutationFn: (body: LimitsIn) => AppSettingsService.putLimits({ body }),
    onSuccess: () => {
      setPending(undefined)
      showSuccessToast("Limiti salvati")
      queryClient.invalidateQueries({ queryKey: [K.sourcesLimits] })
    },
    onError: (err: Error, body) => {
      if (err instanceof AxiosError && err.response?.status === 409) {
        setPending({ body, warning: String(err.response.data?.detail ?? "") })
        return
      }
      handleError.bind(showErrorToast)(err)
    },
  })
  const savePages = (body: LimitsIn, revert: () => void) =>
    save.mutate(body, {
      onError: (err) => {
        // il 409 apre la conferma qui sotto; ogni altro errore rimette il valore salvato
        if (!(err instanceof AxiosError && err.response?.status === 409))
          revert()
      },
    })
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
        <p className="text-muted-foreground">
          Sempre attivi: blocco degli indirizzi della rete di casa e limiti
          delle API.
        </p>
        {pending && (
          <Alert variant="destructive" data-testid="avviso-limiti">
            <AlertDescription className="flex flex-col gap-2">
              <span>{pending.warning}</span>
              <span className="flex gap-2">
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    save.mutate({ ...pending.body, conferma: true })
                  }
                >
                  Confermo, spegni
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setPending(undefined)}
                >
                  Annulla
                </Button>
              </span>
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  )
}
