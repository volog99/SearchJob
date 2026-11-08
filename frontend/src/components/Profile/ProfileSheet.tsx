import { Link } from "@tanstack/react-router"

import type { Profile } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import AnswerBank from "./AnswerBank"
import Contacts from "./Contacts"
import Findings from "./Findings"

type Work = {
  name?: string
  position?: string
  startDate?: string
  endDate?: string
}
type Sheet = {
  work?: Work[]
  skills?: { name?: string }[]
  attestati?: { nome?: string }[]
  patenti?: { categorie?: string[]; cqc?: boolean }[]
  languages?: { language?: string; fluency?: string }[]
}

export default function ProfileSheet({ profile }: { profile: Profile }) {
  const sheet = (profile.sheet ?? {}) as Sheet
  const id = profile.id ?? ""
  const chips = [
    ...(sheet.patenti ?? []).map(
      (p) =>
        `Patente ${(p.categorie ?? []).join(", ")}${p.cqc ? " + CQC" : ""}`,
    ),
    ...(sheet.attestati ?? []).map((a) => a.nome ?? ""),
    ...(sheet.skills ?? []).map((s) => s.name ?? ""),
    ...(sheet.languages ?? []).map(
      (l) => `${l.language}${l.fluency ? ` ${l.fluency}` : ""}`,
    ),
  ].filter(Boolean)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Il tuo profilo</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Findings profileId={id} />
        <Contacts profileId={id} />
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted/50 p-3">
          <div className="text-sm">
            <div className="font-semibold">Preferenze di ricerca</div>
            <div className="text-muted-foreground">
              Tutte facoltative: lascia vuoto per nessun limite.
            </div>
          </div>
          <Button asChild variant="outline">
            <Link to="/preferenze">Modifica preferenze</Link>
          </Button>
        </div>
        <AnswerBank profileId={id} />
        <h3 className="text-sm font-semibold text-muted-foreground">
          Esperienze
        </h3>
        {(sheet.work ?? []).length === 0 && (
          <p className="text-sm text-muted-foreground">
            Carica il CV o il percorso lavoratore per compilarle.
          </p>
        )}
        {(sheet.work ?? []).map((w, i) => (
          <div key={`${w.name}-${i}`} className="text-sm">
            <b>{w.position || "Ruolo"}</b> — {w.name}{" "}
            <span className="text-muted-foreground">
              · {w.startDate ?? "?"} – {w.endDate ?? "oggi"}
            </span>
          </div>
        ))}
        {chips.length > 0 && (
          <>
            <h3 className="text-sm font-semibold text-muted-foreground">
              Competenze, patenti e attestati
            </h3>
            <div className="flex flex-wrap gap-2">
              {chips.map((c, i) => (
                <Badge key={`${c}-${i}`} variant="secondary">
                  {c}
                </Badge>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}
