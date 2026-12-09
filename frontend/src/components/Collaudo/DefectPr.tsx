// Difetto e PR, un solo componente per elenco delle missioni, passi, scheda e «Tutte le voci» (spec missioni,
// requisiti 3 e 4): la gravità è sempre una parola, la PR dice se è unita (`qui`) o solo su GitHub.
import { GitPullRequest, RotateCw, X } from "lucide-react"
import { createContext, useContext } from "react"

import type { CollaudoGit } from "@/client"

/** Stato di `/collaudo/git`. Senza git `unite` è `null`: la PR si mostra senza stato. */
export const GitState = createContext<CollaudoGit | null>(null)
export const useMergedPr = (pr: number | null | undefined) => {
  const git = useContext(GitState)
  return pr ? (git?.unite?.[String(pr)] ?? null) : null
}

/** «Riprova» di un difetto: spenta quando la PR collegata non è nel codice che gira; senza git resta accesa. */
export function useRetry(pr: number | null | undefined) {
  const git = useContext(GitState)
  const unite = git?.unite
  const merged = useMergedPr(pr)
  if (!pr) return { blocked: false, label: "Riprova" }
  if (!unite) return { blocked: false, label: `Riprova (PR #${pr})` }
  if (merged === "qui")
    return { blocked: false, label: `Riprova con la correzione (PR #${pr})` }
  return {
    blocked: true,
    label:
      merged === "github"
        ? `Riprova dopo l'aggiornamento (PR #${pr})`
        : `Riprova quando la PR #${pr} è unita`,
    why:
      merged !== "github"
        ? `La PR #${pr} non è ancora unita: Carlo la unisce, poi aggiorna e riavvia.`
        : git?.da_riavviare?.includes(pr)
          ? "La correzione è già nella cartella: riavvia SearchJob."
          : "La correzione è su GitHub: Carlo aggiorna e riavvia.",
  }
}

const WHERE = { qui: "unita", github: "su GitHub" } as const

export function PrTag({ pr }: { pr: number | null | undefined }) {
  const merged = useMergedPr(pr)
  const git = useContext(GitState)
  if (!pr) return null
  return (
    <>
      <span className={`prtag${merged ? ` ${merged}` : ""}`}>
        <GitPullRequest aria-hidden className="ic" />
        PR <span className="mono">#{pr}</span>
        {merged && ` ${WHERE[merged]}`}
      </span>
      {merged === "github" && (
        <span className="restart">
          <RotateCw aria-hidden className="ic" />
          {git?.da_riavviare?.includes(pr)
            ? "Aggiornato: riavvia"
            : "Carlo aggiorna, poi riavvia"}
        </span>
      )}
    </>
  )
}

export default function DefectPr({
  gravita,
  titolo,
  pr,
  owner,
}: {
  gravita?: string | null
  titolo?: string | null
  pr?: number | null
  /** «Tuo» o «di Carlo», solo nelle missioni miste (requisito 15). */
  owner?: string | null
}) {
  return (
    <span className="defpr">
      <span className="deftag">
        <X aria-hidden className="ic" />
        {gravita ? `Difetto ${gravita}` : "Difetto"}
        {owner && <span className="own">· {owner}</span>}
      </span>
      <PrTag pr={pr} />
      {titolo && <span className="deftitle">Difetto: {titolo}</span>}
    </span>
  )
}
