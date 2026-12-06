// Una colonna della scheda (Carlo o Capo): ultima prova con esito, ora e durata, nota, difetto e screenshot. La
// colonna di questo server ha anche «Inizia prova» / «Riprova»; l'altra è in sola lettura.
import { GitPullRequest, Play } from "lucide-react"

import type { CollaudoAttempt } from "@/client"
import { OutcomeMark } from "./ItemRow"
import {
  COLUMN_LABEL,
  type Column,
  durationText,
  OUTCOME_LABEL,
  whenText,
} from "./model"
import { type Shot, Thumb } from "./ShotViewer"

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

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
  const label = !attempt
    ? "Inizia prova"
    : retry
      ? `Riprova${d?.pr ? ` (dopo PR #${d.pr})` : ""}`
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
            {OUTCOME_LABEL[attempt.esito]} · prova {attempt.prova}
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
          {d && (d.gravita || d.causa || d.titolo || d.pr) && (
            <span className="def">
              <span>
                {d.gravita && (
                  <span className="badge b-difetto">{cap(d.gravita)}</span>
                )}{" "}
                {d.causa && <span className="badge">Causa: {d.causa}</span>}
              </span>
              {d.titolo && <span>{d.titolo}</span>}
              {d.pr && (
                <span>
                  <span className="badge">
                    <GitPullRequest
                      aria-hidden
                      className="ic"
                      style={{ width: 14, height: 14 }}
                    />
                    PR <span className="mono">#{d.pr}</span>
                  </span>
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
            onClick={onStart}
          >
            <Play aria-hidden className="ic" />
            {label}
          </button>
          {!attempt && (
            <span className="when">
              Senza «Inizia prova» l'inizio è stimato: salvataggio meno 2
              minuti.
            </span>
          )}
        </>
      )}
      {!own && (
        <span className="when">
          Sola lettura: la scrive l'altra installazione.
        </span>
      )}
    </section>
  )
}
