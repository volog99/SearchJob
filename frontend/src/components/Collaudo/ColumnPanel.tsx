// Una colonna della scheda (Carlo o Capo): ultima prova con esito, ora e durata, nota, difetto e screenshot. La
// colonna di questo server ha anche «Inizia prova» / «Riprova»; l'altra è in sola lettura.
import { Play } from "lucide-react"

import type { CollaudoAttempt } from "@/client"
import DefectPr, { useRetry } from "./DefectPr"
import { OutcomeMark } from "./ItemRow"
import {
  COLUMN_LABEL,
  type Column,
  durationText,
  OUTCOME_LABEL,
  whenText,
} from "./model"
import { type Shot, Thumb } from "./ShotViewer"

export default function ColumnPanel({
  column,
  attempt,
  giro,
  own,
  readOnly,
  waiting,
  onStart,
  onOpenShot,
}: {
  column: Column
  attempt: CollaudoAttempt | null | undefined
  giro: number
  /** Questo server scrive questa colonna. */
  own: boolean
  /** Giro passato: niente scrittura. */
  readOnly: boolean
  /** Si sta già segnando una prova. */
  waiting: boolean
  onStart: () => void
  onOpenShot: (shots: Shot[], index: number) => void
}) {
  const d = attempt?.difetto
  const shots: Shot[] = (attempt?.screenshot ?? []).map((nome) => ({
    giro,
    voce: attempt?.voce ?? "",
    nome,
  }))
  const retry = attempt?.esito === "difetto"
  // con la correzione non ancora nel codice che gira, riprovare non proverebbe nulla
  const again = useRetry(retry ? d?.pr : null)
  const notHere = again.blocked
  const label = !attempt
    ? "Inizia prova"
    : retry
      ? again.label
      : "Correggi con una prova nuova"
  return (
    <section
      className="col"
      aria-label={COLUMN_LABEL[column]}
      data-testid={`collaudo-colonna-${column}`}
    >
      <span className="colh">{COLUMN_LABEL[column]}</span>
      {attempt ? (
        <>
          <span
            className={`badge b-${attempt.esito}`}
            style={{ width: "max-content" }}
          >
            {/* un difetto con i suoi dati lo dice già la pastiglia qui sotto */}
            {attempt.esito === "difetto" && d
              ? `Prova ${attempt.prova}`
              : `${OUTCOME_LABEL[attempt.esito]} · prova ${attempt.prova}`}
          </span>
          <span className="when mono">
            {whenText(attempt.inizio)} ·{" "}
            {durationText(attempt.inizio, attempt.fine)}
            {attempt.inizio_stimato ? " · inizio stimato" : ""}
          </span>
          {attempt.nota && <span className="note">«{attempt.nota}»</span>}
          {attempt.esito === "bloccata" && attempt.bloccata_da && (
            <span className="hint">
              Ferma questa voce:{" "}
              <span className="mono">{attempt.bloccata_da}</span>
            </span>
          )}
          {d &&
            (attempt.esito === "difetto" ||
              d.gravita ||
              d.causa ||
              d.titolo ||
              d.pr) && (
              <span className="def">
                <DefectPr gravita={d.gravita} titolo={d.titolo} pr={d.pr} />
                {d.causa && (
                  <span>
                    <span className="badge">Causa: {d.causa}</span>
                  </span>
                )}
              </span>
            )}
          {shots.length > 0 && (
            <>
              <span className="thumbs">
                {shots.map((s, i) => (
                  <Thumb
                    key={s.nome}
                    shot={s}
                    label={`Apri lo screenshot ${i + 1} di ${shots.length}`}
                    onOpen={() => onOpenShot(shots, i)}
                  />
                ))}
              </span>
              <span className="when">
                {shots.length} screenshot · clic per ingrandire
              </span>
            </>
          )}
        </>
      ) : (
        <OutcomeMark outcome="da_fare" long />
      )}
      {own && !readOnly && !waiting && (
        <>
          {retry && d?.pr && (
            <span className="hint">
              La PR <span className="mono">#{d.pr}</span> è stata indicata: la
              prova nuova si aggiunge, la vecchia resta nella storia.
            </span>
          )}
          <button
            type="button"
            className="btn p"
            style={{ width: "max-content" }}
            disabled={notHere}
            aria-describedby={notHere ? `non-qui-${column}` : undefined}
            onClick={onStart}
          >
            <Play aria-hidden className="ic" />
            {label}
          </button>
          {notHere && (
            <span className="hint" id={`non-qui-${column}`}>
              La correzione non è ancora nel codice che gira.
            </span>
          )}
        </>
      )}
      {!own && !attempt && (
        <span className="when">
          Sola lettura: la scrive l'altra installazione.
        </span>
      )}
    </section>
  )
}
