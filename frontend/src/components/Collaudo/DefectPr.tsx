// Difetto e PR, un solo componente per elenco delle missioni, passi, scheda e «Tutte le voci» (spec missioni,
// requisiti 3 e 4): la gravità è sempre una parola, la PR dice se è unita (`qui`) o solo su GitHub.
import { GitPullRequest, X } from "lucide-react"
import { createContext, useContext } from "react"

import type { CollaudoGit } from "@/client"

/** `unite` di `/collaudo/git`: vuoto o `null` senza git (la PR si mostra senza stato). */
export const MergedPrs = createContext<CollaudoGit["unite"]>(null)
export const useMergedPr = (pr: number | null | undefined) => {
  const merged = useContext(MergedPrs)
  return pr ? (merged?.[String(pr)] ?? null) : null
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const WHERE = { qui: "unita", github: "su GitHub" } as const

export function PrTag({
  pr,
  short = false,
}: {
  pr: number | null | undefined
  /** Solo il numero: nelle righe strette di «Tutte le voci». */
  short?: boolean
}) {
  const merged = useMergedPr(pr)
  if (!pr) return null
  if (short) return <span className="mono">#{pr}</span>
  return (
    <span className={`prtag${merged ? ` ${merged}` : ""}`}>
      <GitPullRequest aria-hidden className="ic" />
      PR <span className="mono">#{pr}</span>
      {merged && ` ${WHERE[merged]}`}
    </span>
  )
}

export default function DefectPr({
  gravita,
  titolo,
  pr,
  owner,
  row = false,
}: {
  gravita?: string | null
  titolo?: string | null
  pr?: number | null
  /** «Tuo» o «di Carlo», solo nelle missioni miste (requisito 15). */
  owner?: string | null
  /** In riga: gravità e titolo tagliato con il testo intero nel tooltip; la PR sta nella sua colonna. */
  row?: boolean
}) {
  const severity = gravita ? cap(gravita) : null
  if (row)
    return (
      <span
        className="dif"
        title={`${severity ? `${severity}: ` : ""}${titolo ?? "difetto senza titolo"}`}
      >
        {severity && <b>{severity}</b>}
        {titolo}
      </span>
    )
  return (
    <span className="defpr">
      <span className="deftag">
        <X aria-hidden className="ic" />
        {severity ? `Difetto ${gravita}` : "Difetto"}
        {owner && <span className="own">· {owner}</span>}
      </span>
      <PrTag pr={pr} />
      {titolo && <span className="deftitle">{titolo}</span>}
    </span>
  )
}
