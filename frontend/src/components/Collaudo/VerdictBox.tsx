// Il verdetto del tester: l'atteso finale sta accanto ai pulsanti (requisito 5), nota facoltativa, nessun
// «Annulla»: un verdetto si cambia dandone un altro.
import { Check, Target, X } from "lucide-react"
import { useState } from "react"

import { CollaudoService } from "@/client"
import { extractErrorMessage } from "@/utils"
import DefectPr from "./DefectPr"
import { composition, type Mission, ownerLabel, tester } from "./missionModel"
import { COLUMN_LABEL, type Column } from "./model"
import Rich from "./Rich"

export default function VerdictBox({
  mission,
  own,
  readOnly,
  onSaved,
}: {
  mission: Mission
  own: Column
  readOnly: boolean
  onSaved: () => void
}) {
  const [nota, setNota] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const m = mission.missione
  const mine = tester(mission, own)
  const canWrite = !!mine?.giudica && !readOnly
  const said = mine?.verdetto?.verdetto
  const open = mission.passi.some((s) => s.stato === "difetto")
  const why = mission.si_ammesso
    ? null
    : open
      ? "C'è un difetto aperto: puoi solo dire «No»."
      : "Non tutti i passi sono fatti: per ora puoi solo dire «No»."
  const defects = mission.passi.filter(
    (s) => s.stato === "difetto" || s.stato === "da_riprovare",
  )

  const give = async (verdetto: "si" | "no") => {
    setBusy(true)
    setError(null)
    try {
      await CollaudoService.collaudoVerdict({
        body: {
          missione: m.id,
          colonna: own,
          verdetto,
          nota: nota.trim() || null,
        },
      })
      setNota("")
      onSaved()
    } catch (e) {
      setError(extractErrorMessage(e as Error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="step verdict" data-testid="collaudo-verdetto">
      <div className="shd">
        <b>{mine?.giudica ? "Il tuo verdetto" : "Verdetto"}</b>
      </div>
      <h2>È andata così?</h2>
      <div className="expect">
        <span className="elab">
          <Target aria-hidden className="ic" />
          Alla fine deve succedere
        </span>
        <p>
          <Rich text={m.atteso || "—"} />
        </p>
      </div>
      {canWrite ? (
        <>
          <div className="vbtns">
            <button
              type="button"
              className="dk dk-ok"
              disabled={busy || !mission.si_ammesso}
              aria-pressed={!!mine?.valido && said === "si"}
              aria-describedby={why ? "collaudo-perche" : undefined}
              onClick={() => void give("si")}
            >
              <Check aria-hidden className="ic" />È andata così
            </button>
            <button
              type="button"
              className="dk dk-difetto"
              disabled={busy}
              aria-pressed={!!mine?.valido && said === "no"}
              onClick={() => void give("no")}
            >
              <X aria-hidden className="ic" />
              No
            </button>
          </div>
          {why && (
            <p className="hint" id="collaudo-perche">
              {why}
            </p>
          )}
          {mine?.verdetto && !mine.valido && (
            <p className="hint" role="status">
              Il verdetto di prima non vale più: i passi sono cambiati.
            </p>
          )}
          <label className="fl">
            <span>Nota (facoltativa)</span>
            <textarea
              className="inp"
              value={nota}
              maxLength={2000}
              onChange={(e) => setNota(e.target.value)}
            />
          </label>
        </>
      ) : (
        <p className="hint">
          {readOnly
            ? "Giro passato: solo lettura."
            : "Questa missione la giudica l'altro tester."}
        </p>
      )}
      {mine?.verdetto?.nota && (
        <p className="note">La tua nota: «{mine.verdetto.nota}»</p>
      )}
      <div className="vsum">
        {(["capo", "carlo"] as const).map((c) => {
          const steps = mission.passi.filter((s) => s.colonna === c)
          if (steps.length === 0) return null
          return (
            <p key={c}>
              <b>Esiti di {COLUMN_LABEL[c]}:</b> {composition(steps)}
            </p>
          )
        })}
        {defects.map((s) => (
          <p key={s.voce}>
            <span className="mono">{s.voce}</span>{" "}
            <DefectPr
              gravita={s.gravita}
              titolo={s.titolo}
              pr={s.pr}
              owner={ownerLabel(mission, s.colonna, own)}
            />
          </p>
        ))}
      </div>
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
    </div>
  )
}
