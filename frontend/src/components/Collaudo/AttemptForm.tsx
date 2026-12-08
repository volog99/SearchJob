// Segnare una prova (solo la colonna di questo server): esito, gravità, causa, titolo, PR, nota, screenshot. Nessun
// campo è obbligatorio, tranne scegliere l'esito. Gli screenshot si caricano al salvataggio, poi si scrive la prova.
import { Ban, Check, Pause, SkipForward, X } from "lucide-react"
import { type ComponentType, useEffect, useRef, useState } from "react"

import {
  type CollaudoAttempt,
  type CollaudoDefect,
  CollaudoService,
} from "@/client"
import { extractErrorMessage } from "@/utils"
import { CAUSES, type Column, SEVERITIES, whenText } from "./model"
import ShotPicker from "./ShotPicker"

export type Esito = Exclude<CollaudoAttempt["esito"], "tolta">
const CHOICES: [Esito, string, ComponentType<{ className?: string }>][] = [
  ["ok", "Ok", Check],
  ["difetto", "Difetto", X],
  ["attesa", "In attesa", Pause],
  ["bloccata", "Bloccata", Ban],
  ["saltata", "Saltata", SkipForward],
]
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

export default function AttemptForm({
  voce,
  colonna,
  motivo,
  dopoPr,
  inizio,
  others,
  onSaved,
  hasNext,
  onCancel,
  missione,
  initialEsito = null,
  initialFiles = [],
  cancelLabel = "Annulla",
}: {
  voce: string
  colonna: Column
  motivo: NonNullable<CollaudoAttempt["motivo"]>
  dopoPr: number | null
  inizio: string | null
  others: string[]
  onSaved: (a: CollaudoAttempt, next: boolean) => void
  /** C'è un'altra voce da fare dopo questa: compare «Salva e vai alla prossima». */
  hasNext: boolean
  onCancel: () => void
  /** Modulo aperto da un passo: la prova si collega alla missione. */
  missione?: string
  initialEsito?: Esito | null
  initialFiles?: File[]
  /** In una missione «Chiudi»: dopo il salvataggio non esiste un annulla. */
  cancelLabel?: string
}) {
  const [esito, setEsito] = useState<Esito | null>(initialEsito)
  const [gravita, setGravita] = useState<CollaudoDefect["gravita"]>(null)
  const [causa, setCausa] = useState<CollaudoDefect["causa"]>(null)
  const [titolo, setTitolo] = useState("")
  const [pr, setPr] = useState("")
  const [nota, setNota] = useState("")
  const [bloccata, setBloccata] = useState("")
  const [files, setFiles] = useState<File[]>(initialFiles)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // il fuoco entra nel modulo: i tasti 1-5 e Ctrl+Invio funzionano subito, senza un clic in più
  const formRef = useRef<HTMLFormElement>(null)
  useEffect(() => {
    formRef.current?.focus()
  }, [])

  // gli screenshot già caricati in un tentativo andato male non si ricaricano
  const uploaded = useRef(new Map<File, string>())
  const save = async (next = false) => {
    if (!esito || busy) return
    setBusy(true)
    setError(null)
    try {
      const names: string[] = []
      for (const file of files) {
        let name = uploaded.current.get(file)
        if (!name) {
          const r = await CollaudoService.collaudoScreenshot({
            body: { file, voce, colonna },
          })
          name = r.data.nome
          uploaded.current.set(file, name)
        }
        names.push(name)
      }
      const prNumber = Number.parseInt(pr.replace(/\D/g, ""), 10)
      const { data } = await CollaudoService.collaudoRecord({
        body: {
          voce,
          colonna,
          esito,
          nota: nota.trim() || null,
          difetto:
            esito === "difetto"
              ? {
                  gravita,
                  causa,
                  titolo: titolo.trim() || null,
                  pr: Number.isNaN(prNumber) ? null : prNumber,
                }
              : null,
          bloccata_da: esito === "bloccata" ? bloccata || null : null,
          dopo_pr: dopoPr,
          screenshot: names,
          motivo,
          missione,
        },
      })
      onSaved(data, next)
    } catch (e) {
      setError(extractErrorMessage(e as Error))
      setBusy(false)
    }
  }

  return (
    <form
      ref={formRef}
      tabIndex={-1}
      className="form"
      data-testid="collaudo-modulo"
      onKeyDown={(e) => {
        if (e.ctrlKey && e.key === "Enter") {
          e.preventDefault()
          void save(hasNext)
          return
        }
        // 1-5 scelgono l'esito, ma mai mentre si scrive in un campo
        const t = e.target as HTMLElement
        if (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || e.ctrlKey) return
        if (e.altKey || e.metaKey) return
        const choice = CHOICES[Number(e.key) - 1]
        if (choice) setEsito(choice[0])
      }}
      onSubmit={(e) => {
        e.preventDefault()
        void save()
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <span className="colh">
          {cap(colonna)} · {motivo}
        </span>
        <span className="when mono">
          {inizio ? `iniziata ${whenText(inizio)}` : "inizio stimato"}
        </span>
      </div>
      <fieldset className="fl fs">
        <legend>Esito</legend>
        <div className="seg">
          {CHOICES.map(([value, label, Icon], at) => (
            <button
              key={value}
              type="button"
              title={`${label} (tasto ${at + 1})`}
              aria-keyshortcuts={String(at + 1)}
              className={value === "difetto" ? "bad" : undefined}
              aria-pressed={esito === value}
              onClick={() => setEsito(value)}
            >
              <Icon aria-hidden className="ic" />
              {label}
            </button>
          ))}
        </div>
      </fieldset>
      {esito === "difetto" && (
        <>
          <div
            className="two"
            style={{ gridTemplateColumns: "minmax(0,1.3fr) minmax(0,1fr)" }}
          >
            <fieldset className="fl fs">
              <legend>Gravità</legend>
              <div className="seg">
                {SEVERITIES.map((s) => (
                  <button
                    key={s}
                    type="button"
                    aria-pressed={gravita === s}
                    onClick={() => setGravita(gravita === s ? null : s)}
                  >
                    {cap(s)}
                  </button>
                ))}
              </div>
            </fieldset>
            <fieldset className="fl fs">
              <legend>Causa</legend>
              <div className="seg">
                {CAUSES.map((c) => (
                  <button
                    key={c}
                    type="button"
                    aria-pressed={causa === c}
                    onClick={() => setCausa(causa === c ? null : c)}
                  >
                    {cap(c)}
                  </button>
                ))}
              </div>
            </fieldset>
          </div>
          <div className="two">
            <label className="fl">
              <span>Titolo del difetto</span>
              <input
                className="inp"
                value={titolo}
                maxLength={200}
                onChange={(e) => setTitolo(e.target.value)}
              />
            </label>
            <label className="fl">
              <span>PR</span>
              <input
                className="inp"
                inputMode="numeric"
                placeholder="# (facoltativa)"
                value={pr}
                onChange={(e) => setPr(e.target.value)}
              />
            </label>
          </div>
        </>
      )}
      {esito === "bloccata" && (
        <label className="fl">
          <span>Bloccata da quale voce</span>
          <input
            className="inp"
            list="collaudo-voci"
            value={bloccata}
            onChange={(e) => setBloccata(e.target.value)}
          />
          <datalist id="collaudo-voci">
            {others.map((id) => (
              <option key={id} value={id} />
            ))}
          </datalist>
        </label>
      )}
      <label className="fl">
        <span>{esito === "saltata" ? "Motivo" : "Nota"}</span>
        <textarea
          className="inp"
          value={nota}
          maxLength={2000}
          onChange={(e) => setNota(e.target.value)}
        />
      </label>
      <ShotPicker files={files} onChange={setFiles} />
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
      <div className="foot">
        <span className="stat">
          {esito ? "Nessun altro campo è obbligatorio" : "Scegli un esito"}
        </span>
        <button type="button" className="btn g" onClick={onCancel}>
          {cancelLabel}
        </button>
        {hasNext && (
          <button
            type="button"
            className="btn"
            disabled={!esito || busy}
            title="Ctrl+Invio"
            aria-keyshortcuts="Control+Enter"
            onClick={() => void save(true)}
          >
            Salva e vai alla prossima da fare
          </button>
        )}
        <button
          type="submit"
          className="btn p"
          disabled={!esito || busy}
          title={hasNext ? undefined : "Ctrl+Invio"}
        >
          {busy ? "Salvo…" : "Salva prova"}
        </button>
      </div>
    </form>
  )
}
