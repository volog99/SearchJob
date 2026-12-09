// Il passo di una missione: cosa fare, cosa deve succedere e come segnare l'esito. Ok si salva al clic; gli altri
// esiti aprono il modulo di sempre (nessun campo obbligatorio). Un esito sbagliato si corregge con una prova nuova.
import {
  Ban,
  Check,
  Eye,
  Pause,
  PhoneCall,
  SkipForward,
  TriangleAlert,
  X,
} from "lucide-react"
import { type ComponentType, useEffect, useState } from "react"

import {
  type CollaudoAttempt,
  CollaudoService,
  type CollaudoStep,
} from "@/client"
import { extractErrorMessage } from "@/utils"
import AttemptForm, { type Esito } from "./AttemptForm"
import DefectPr, { useRetry } from "./DefectPr"
import { isShared, type Mission, ownerLabel } from "./missionModel"
import { COLUMN_LABEL, type Column, type Item, imagesOf } from "./model"
import Rich from "./Rich"
import { StepMark } from "./StatusBadge"

type Writing = { esito: Esito | null; files: File[] }

const DOCK: [Esito, string, ComponentType<{ className?: string }>][] = [
  ["ok", "Ok", Check],
  ["difetto", "Difetto", X],
  ["attesa", "In attesa", Pause],
  ["bloccata", "Bloccata", Ban],
  ["saltata", "Saltata", SkipForward],
]

export default function StepPanel({
  mission,
  index,
  step,
  item,
  own,
  readOnly,
  inizio,
  others,
  compact,
  hidden,
  onSaved,
  onOpenSheet,
}: {
  mission: Mission
  index: number
  step: CollaudoStep
  item: Item | undefined
  own: Column
  readOnly: boolean
  /** Inizio segnato dal server per questo passo (per il Monitor). */
  inizio: string | null
  others: string[]
  /** A fisarmonica la riga sopra dice già numero, id ed elemento (requisito 6). */
  compact: boolean
  /** La scheda di una voce è aperta sopra: niente tasti né incolla. */
  hidden: boolean
  onSaved: (a: CollaudoAttempt) => void
  onOpenSheet: (voce: string) => void
}) {
  const state = mission.passi[index]
  const [writing, setWriting] = useState<Writing | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const mine = state.colonna === own
  const present = state.stato !== "non_presente"
  const writable = mine && present && !readOnly
  const marked = state.esito != null
  const retry = state.esito === "difetto"
  const again = useRetry(retry ? state.pr : null)
  const notHere = again.blocked
  const motivo = !marked ? "prova" : retry ? "riprova" : "correzione"
  const dopoPr = retry ? (state.pr ?? null) : null

  const record = async (esito: Esito) => {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      const { data } = await CollaudoService.collaudoRecord({
        body: {
          voce: step.voce,
          colonna: own,
          esito,
          motivo,
          dopo_pr: dopoPr,
          missione: mission.missione.id,
        },
      })
      // `busy` resta: finché le missioni non si rileggono il passo sembra vuoto e un secondo clic farebbe una
      // seconda prova
      onSaved(data)
    } catch (e) {
      setError(extractErrorMessage(e as Error))
      setBusy(false)
    }
  }
  const choose = (esito: Esito) => {
    if (esito === "ok") void record(esito)
    else setWriting({ esito, files: [] })
  }

  // 1-5 e Ctrl+V valgono anche senza aver aperto il modulo
  const dock = writable && !marked && !writing
  useEffect(() => {
    if (!dock || hidden) return
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) return
      if (e.ctrlKey || e.altKey || e.metaKey || e.repeat) return
      const picked = DOCK[Number(e.key) - 1]
      if (!picked) return
      e.preventDefault()
      choose(picked[0])
    }
    const onPaste = (e: ClipboardEvent) => {
      const files = imagesOf(e.clipboardData)
      if (files.length === 0) return
      e.preventDefault()
      setWriting({ esito: null, files })
    }
    window.addEventListener("keydown", onKey)
    document.addEventListener("paste", onPaste)
    return () => {
      window.removeEventListener("keydown", onKey)
      document.removeEventListener("paste", onPaste)
    }
  })

  const shared = isShared(mission)
  // un solo segno di chi tocca: «Tocca a te» al mio turno; nelle missioni a due, di chi è il passo dell'altro
  const who =
    state.di_turno && mine ? (
      <span className="turn">Tocca a te</span>
    ) : shared && !mine ? (
      <span className="turn other">Lo fa {COLUMN_LABEL[state.colonna]}</span>
    ) : null

  return (
    <div className="step" data-testid="collaudo-passo">
      {compact && who && <div className="shd">{who}</div>}
      {!compact && (
        <>
          <div className="shd">
            {who}
            <b>
              Passo {index + 1} di {mission.passi.length}
            </b>
          </div>
          <div className="sid">
            <span className="mono">{step.voce}</span> {item?.elemento}
          </div>
        </>
      )}
      {!present && (
        <p className="hint" role="status">
          Voce non presente in questa versione: gli esiti sono spenti.
        </p>
      )}
      <p className="todo">
        <Rich text={step.fare || "Nessuna istruzione scritta."} />
      </p>
      {step.rischio && (
        <p className="warn" data-testid="collaudo-rischio">
          <TriangleAlert aria-hidden className="ic" />
          <span>
            <b>Non si annulla:</b> <Rich text={step.non_si_annulla ?? ""} />
          </span>
        </p>
      )}
      <div className="expect">
        <span className="elab">
          <Check aria-hidden className="ic" />
          Cosa deve succedere
        </span>
        <p>
          <Rich text={step.atteso || "—"} />
        </p>
        {step.monitor && (
          <p className="aside">
            <Eye aria-hidden className="ic" />
            <span>
              <b>Monitor:</b> <Rich text={step.monitor} />
            </span>
          </p>
        )}
        {step.fermati && (
          <p className="aside">
            <PhoneCall aria-hidden className="ic" />
            <span>
              <b>Fermati e chiama Carlo se:</b> <Rich text={step.fermati} />
            </span>
          </p>
        )}
      </div>
      {marked && !writing && (
        <div className="result" data-testid="collaudo-esito">
          <span className="rline">
            <span className="rwho">
              {mine
                ? "Il tuo esito"
                : `Esito di ${COLUMN_LABEL[state.colonna]}`}
            </span>
            {/* un difetto aperto lo dice il componente qui sotto */}
            {state.stato !== "difetto" && <StepMark stato={state.stato} word />}
            <span className="mono">prova {state.prova}</span>
          </span>
          {retry && (
            <DefectPr
              gravita={state.gravita}
              titolo={state.titolo}
              pr={state.pr}
              owner={ownerLabel(mission, state.colonna, own)}
            />
          )}
        </div>
      )}
      {!mine && !marked && present && (
        <p className="hint">
          Lo segna {COLUMN_LABEL[state.colonna]}, dal suo server.
        </p>
      )}
      {writing ? (
        <AttemptForm
          voce={step.voce}
          colonna={own}
          motivo={motivo}
          dopoPr={dopoPr}
          inizio={inizio}
          others={others}
          missione={mission.missione.id}
          initialEsito={writing.esito}
          initialFiles={writing.files}
          cancelLabel="Chiudi"
          hasNext={false}
          onCancel={() => setWriting(null)}
          onSaved={(a) => {
            setWriting(null)
            onSaved(a)
          }}
        />
      ) : (
        <>
          {dock && (
            <fieldset className="dock">
              <legend>Com'è andata?</legend>
              {DOCK.map(([esito, label, Glyph], at) => (
                <button
                  key={esito}
                  type="button"
                  className={`dk dk-${esito}`}
                  disabled={busy}
                  aria-keyshortcuts={String(at + 1)}
                  onClick={() => choose(esito)}
                >
                  <Glyph aria-hidden className="ic" />
                  {label}
                  <kbd aria-hidden>{at + 1}</kbd>
                </button>
              ))}
            </fieldset>
          )}
          <div className="sacts">
            {writable && marked && (
              <button
                type="button"
                className="btn p"
                disabled={notHere}
                aria-describedby={notHere ? "collaudo-non-qui" : undefined}
                onClick={() => setWriting({ esito: null, files: [] })}
              >
                {retry ? again.label : "Correggi con una prova nuova"}
              </button>
            )}
            {writable && marked && notHere && (
              <p
                className="hint"
                id="collaudo-non-qui"
                style={{ flexBasis: "100%" }}
              >
                {again.why}
              </p>
            )}
            {dock && (
              <button
                type="button"
                className="linkb"
                onClick={() => setWriting({ esito: null, files: [] })}
              >
                Aggiungi nota o screenshot
              </button>
            )}
            {present && (
              <button
                type="button"
                className="linkb"
                onClick={() => onOpenSheet(step.voce)}
              >
                Apri la scheda della voce
              </button>
            )}
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
    </div>
  )
}
