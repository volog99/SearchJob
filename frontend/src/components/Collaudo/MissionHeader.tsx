// Intestazione della missione: stessi blocchi, stesso ordine in tutti gli stati (requisito 7).
import { Target, TriangleAlert, User, Users } from "lucide-react"

import { type Mission, tester, whoLabel } from "./missionModel"
import { COLUMN_LABEL, type Column } from "./model"
import Rich from "./Rich"
import StatusBadge from "./StatusBadge"

function verdictText(m: Mission, column: Column): string {
  const t = tester(m, column)
  if (!t?.verdetto) return "da dare"
  const said = t.verdetto.verdetto === "si" ? "È andata così" : "No"
  return t.valido ? said : `da rifare (aveva detto «${said}»)`
}

export default function MissionHeader({
  mission,
  own,
}: {
  mission: Mission
  own: Column
}) {
  const m = mission.missione
  // il mio verdetto per primo
  const judges = mission.colonne
    .filter((t) => t.giudica)
    .sort((a) => (a.colonna === own ? -1 : 1))
  const Who = judges.length > 1 ? Users : User
  return (
    <header className="mhead" data-testid="collaudo-intestazione">
      <h1>{m.titolo || m.id}</h1>
      <div className="mtags">
        <StatusBadge stato={mission.stato} />
        <span className="who">
          <Who aria-hidden className="ic" />
          {whoLabel(mission, own)}
        </span>
      </div>
      {m.obiettivo && (
        <p className="goal">
          <Rich text={m.obiettivo} />
        </p>
      )}
      <p className="final">
        <Target aria-hidden className="ic" />
        <span>
          <b>Alla fine deve succedere:</b> <Rich text={m.atteso || "—"} />
        </span>
      </p>
      <p className="warn">
        <TriangleAlert aria-hidden className="ic" />
        <span>
          <b>Non si annulla:</b> <Rich text={m.non_si_annulla || "—"} />
        </span>
      </p>
      <details className="before">
        <summary>Prima di iniziare</summary>
        <p>
          <Rich text={m.descrizione || "Nessuna descrizione."} />
        </p>
        {m.chiama_carlo && (
          <p>
            <b>Quando chiamare Carlo:</b> <Rich text={m.chiama_carlo} />
          </p>
        )}
      </details>
      <p className="verdicts">
        {judges.map((t) => (
          <span key={t.colonna}>
            Verdetto {COLUMN_LABEL[t.colonna]}:{" "}
            <b>{verdictText(mission, t.colonna)}</b>
          </span>
        ))}
      </p>
    </header>
  )
}
