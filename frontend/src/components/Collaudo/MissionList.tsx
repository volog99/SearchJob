// Elenco delle missioni: gruppi e ordine dal server, avanzamento con la composizione (requisito 8) e difetti.
import DefectPr from "./DefectPr"
import {
  columnsOf,
  composition,
  GROUPS,
  groupLabel,
  type Mission,
  nextText,
  ownerLabel,
  parts,
} from "./missionModel"
import { COLUMN_LABEL, type Column } from "./model"
import StatusBadge from "./StatusBadge"

export function Progress({ steps }: { steps: Mission["passi"] }) {
  return (
    <span className="mbar" aria-hidden>
      {parts(steps).map((p) => (
        <i key={p.stato} className={`seg-${p.stato}`} style={{ flex: p.n }} />
      ))}
    </span>
  )
}

export const openDefects = (m: Mission) =>
  m.passi.filter((s) => s.stato === "difetto" || s.stato === "da_riprovare")

export default function MissionList({
  missions,
  own,
  last,
  onOpen,
}: {
  missions: Mission[]
  own: Column
  /** Ultima missione aperta: tornando all'elenco si evidenzia. */
  last: string | null
  onOpen: (id: string) => void
}) {
  return (
    <div className="mlist">
      {GROUPS.map((g) => {
        const inside = missions.filter((m) => m.gruppo === g)
        if (inside.length === 0) return null
        return (
          <section key={g} aria-label={groupLabel(g, own)}>
            <h2 className="mgroup">
              {groupLabel(g, own)} <span>{inside.length}</span>
            </h2>
            {inside.map((m) => (
              <button
                type="button"
                key={m.missione.id}
                className={`mrow${last === m.missione.id ? " cur" : ""}`}
                data-testid="collaudo-missione"
                data-id={m.missione.id}
                onClick={() => onOpen(m.missione.id)}
              >
                <span className="mmain">
                  <span className="mtitle">
                    {m.missione.titolo || m.missione.id}
                  </span>
                  <span className="msub">
                    <span className="mono">{m.missione.id}</span> ·{" "}
                    {nextText(m, own)}
                  </span>
                  <span className="mtags">
                    <StatusBadge stato={m.stato} />
                    {openDefects(m).map((s) => (
                      <DefectPr
                        key={s.voce}
                        gravita={s.gravita}
                        pr={s.pr}
                        owner={ownerLabel(m, s.colonna, own)}
                      />
                    ))}
                  </span>
                </span>
                <span className="mside">
                  {columnsOf(m, own).map((c) => {
                    const mine = m.passi.filter((s) => s.colonna === c)
                    return (
                      <span key={c} className="mlane">
                        <span className="mwho">{COLUMN_LABEL[c]}</span>
                        <Progress steps={mine} />
                        <span className="mcomp">{composition(mine)}</span>
                      </span>
                    )
                  })}
                </span>
              </button>
            ))}
          </section>
        )
      })}
    </div>
  )
}
