// Ritmo delle richieste (F57): pausa comune tra due richieste allo stesso sito e pause dei singoli siti.
import { type KeyboardEvent, useEffect, useState } from "react"

import { parseNumberInput, rangeError } from "@/components/Settings/numberInput"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

export const PACE_MAX = 120

export function paceValue(
  text: string,
): { value: number | null } | { error: string } {
  const parsed = parseNumberInput(text)
  if ("error" in parsed) return parsed
  const outside = rangeError(parsed.value, 0, PACE_MAX)
  return outside ? { error: outside } : parsed
}

type Props = {
  value: number | undefined
  sites: Record<string, unknown> | undefined
  disabled: boolean
  /** `revert` rimette il valore salvato: da chiamare se il salvataggio fallisce. */
  onSave: (
    body: { request_pace_seconds?: number; site_pace?: Record<string, number> },
    revert: () => void,
  ) => void
}

export default function PaceFields({ value, sites, disabled, onSave }: Props) {
  const shown = value == null ? "" : String(value)
  const [text, setText] = useState(shown)
  const [error, setError] = useState<string | null>(null)
  const [site, setSite] = useState("")
  const [seconds, setSeconds] = useState("")
  const [siteError, setSiteError] = useState<string | null>(null)
  useEffect(() => setText(shown), [shown])
  const saved = Object.fromEntries(
    Object.entries(sites ?? {}).map(([k, v]) => [k, Number(v)]),
  )

  const commit = () => {
    const parsed = paceValue(text)
    if ("error" in parsed) return setError(parsed.error)
    setError(null)
    if (parsed.value == null) return setText(shown)
    if (parsed.value !== value)
      onSave({ request_pace_seconds: parsed.value }, () => setText(shown))
  }
  const add = () => {
    const parsed = paceValue(seconds)
    if (!site.trim())
      return setSiteError("Scrivi il sito, per esempio indeed.com")
    if ("error" in parsed) return setSiteError(parsed.error)
    if (parsed.value == null) return setSiteError("Scrivi i secondi")
    setSiteError(null)
    const name = site
      .trim()
      .toLowerCase()
      .replace(/^https?:\/\//, "")
      .replace(/^www\./, "")
      .split("/")[0]
    onSave({ site_pace: { ...saved, [name]: parsed.value } }, () => {})
    setSite("")
    setSeconds("")
  }
  const onEnter = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return
    e.preventDefault()
    add()
  }
  const drop = (name: string) =>
    onSave(
      {
        site_pace: Object.fromEntries(
          Object.entries(saved).filter(([k]) => k !== name),
        ),
      },
      () => {},
    )

  return (
    <div className="flex flex-col gap-3" data-testid="ritmo-richieste">
      <div className="flex flex-col gap-1">
        <Label htmlFor="limite-pausa">
          Pausa tra due richieste allo stesso sito (secondi)
        </Label>
        <Input
          id="limite-pausa"
          inputMode="decimal"
          className="w-28"
          value={text}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          aria-describedby="limite-pausa-aiuto"
          onChange={(e) => setText(e.target.value)}
          onBlur={commit}
        />
        {error && (
          <span role="alert" className="text-destructive">
            {error}
          </span>
        )}
        <span id="limite-pausa-aiuto" className="text-muted-foreground">
          Più la pausa è lunga, meno rischi di essere bloccato da un sito. Se un
          sito chiede una pausa più lunga nel suo robots.txt, vale quella.
        </span>
      </div>
      <div className="flex flex-col gap-2">
        <span className="font-medium">Pause diverse per singoli siti</span>
        {Object.keys(saved).length === 0 ? (
          <span className="text-muted-foreground">
            Nessun sito: vale la pausa comune.
          </span>
        ) : (
          <ul className="flex flex-col gap-1">
            {Object.entries(saved).map(([name, secs]) => (
              <li key={name} className="flex items-center gap-2">
                <span className="min-w-0 flex-1 truncate">{name}</span>
                <span className="tabular-nums">{secs} s</span>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={disabled}
                  aria-label={`Togli la pausa di ${name}`}
                  onClick={() => drop(name)}
                >
                  Togli
                </Button>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="pausa-sito">Sito</Label>
            <Input
              id="pausa-sito"
              className="w-48"
              placeholder="indeed.com"
              value={site}
              disabled={disabled}
              onChange={(e) => setSite(e.target.value)}
              onKeyDown={onEnter}
            />
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="pausa-sito-secondi">Secondi</Label>
            <Input
              id="pausa-sito-secondi"
              inputMode="decimal"
              className="w-24"
              value={seconds}
              disabled={disabled}
              onChange={(e) => setSeconds(e.target.value)}
              onKeyDown={onEnter}
            />
          </div>
          <Button size="sm" variant="outline" disabled={disabled} onClick={add}>
            Aggiungi
          </Button>
        </div>
        {siteError && (
          <span role="alert" className="text-destructive">
            {siteError}
          </span>
        )}
      </div>
    </div>
  )
}
