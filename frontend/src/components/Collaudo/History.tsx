// Storia della voce: tutte le prove del giro, di tutte e due le colonne, la più recente in alto; sotto le prove dei
// giri passati, in sola lettura. Un clic sceglie la prova di cui si vedono le righe del Monitor.
import { useQueries } from "@tanstack/react-query"

import {
  type CollaudoAttempt,
  type CollaudoRound,
  CollaudoService,
} from "@/client"
import { K } from "@/lib/queryKeys"
import { OutcomeMark } from "./ItemRow"
import { COLUMN_LABEL, whenText } from "./model"

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

export default function History({
  voce,
  rounds,
  viewing,
  count,
  selected,
  onSelect,
}: {
  voce: string
  rounds: CollaudoRound[]
  viewing: number
  /** Cambia a ogni prova nuova del giro in vista: la storia si rilegge. */
  count: number
  selected: number | null
  onSelect: (prova: number) => void
}) {
  const results = useQueries({
    queries: rounds.map((r) => ({
      queryKey: [
        K.collaudo,
        "storia",
        voce,
        r.numero,
        r.numero === viewing ? count : 0,
      ],
      queryFn: async () =>
        (
          await CollaudoService.collaudoHistory({
            path: { voce },
            query: { giro: r.numero },
          })
        ).data,
      meta: { errorToast: false },
    })),
  })
  const lines = rounds
    .map((r, i) => ({ round: r.numero, attempts: results[i]?.data ?? [] }))
    .sort((a, b) =>
      a.round === viewing ? -1 : b.round === viewing ? 1 : b.round - a.round,
    )
  const any = lines.some((l) => l.attempts.length > 0)
  return (
    <div className="sec" style={{ borderBottom: 0 }}>
      <div className="lab" style={{ marginTop: 0 }}>
        Storia
      </div>
      {!any && <p className="hint">Nessuna prova ancora.</p>}
      <div className="hist" data-testid="collaudo-storia">
        {lines.flatMap(({ round, attempts }) =>
          attempts.map((a: CollaudoAttempt) => {
            const old = round !== viewing
            return (
              <button
                key={`${round}-${a.prova}`}
                type="button"
                className={`hl${old ? " old" : ""}`}
                style={{
                  background: "none",
                  border: 0,
                  textAlign: "left",
                  padding: 0,
                }}
                aria-pressed={!old && selected === a.prova}
                disabled={old}
                onClick={() => onSelect(a.prova)}
              >
                <span className="mono">
                  {old ? `giro ${round}` : `prova ${a.prova}`}
                </span>
                <span>{COLUMN_LABEL[a.colonna]}</span>
                <span>
                  <OutcomeMark outcome={a.esito} long /> ·{" "}
                  <span className="mono">{whenText(a.fine)}</span>
                  {a.difetto?.gravita ? ` · ${cap(a.difetto.gravita)}` : ""}
                  {a.difetto?.pr ? (
                    <>
                      {" "}
                      · <span className="mono">#{a.difetto.pr}</span>
                    </>
                  ) : null}
                  {a.motivo === "correzione" ? " · correzione" : ""}
                  {old ? " · sola lettura" : ""}
                </span>
              </button>
            )
          }),
        )}
      </div>
    </div>
  )
}
