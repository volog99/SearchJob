// Pannello «Filtri online (ATS)»: punteggio del CV per un annuncio salvato o incollato (spec Fase 11 §E).
import { useMutation, useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { type AtsReport, CvService, JobsService } from "@/client"
import CvAtsCheck, { type AtsPdf } from "@/components/Profile/CvAtsCheck"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { K } from "@/lib/queryKeys"

const PASTE = "__testo__"
const PART_LABEL: Record<string, string> = {
  parole: "Parole chiave",
  competenze: "Competenze",
  titolo: "Titolo",
  sezioni: "Sezioni",
  date: "Date",
}

export default function AtsPanel({
  profileId,
  beforeCheck,
  pdfCheck,
  onKnow,
  onReadability,
  readabilityPending,
}: {
  profileId: string
  beforeCheck: () => Promise<void>
  pdfCheck?: AtsPdf
  onKnow?: (keyword: string) => void
  onReadability?: () => void
  readabilityPending?: boolean
}) {
  const [choice, setChoice] = useState("")
  const [text, setText] = useState("")
  const jobs = useQuery({
    queryKey: [K.jobs, profileId],
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const check = useMutation({
    mutationFn: async (): Promise<AtsReport> => {
      await beforeCheck()
      const body = choice === PASTE ? { text } : { job_id: choice }
      return CvService.ats({ path: { profile_id: profileId }, body }).then(
        (r) => r.data,
      )
    },
  })
  const report = check.data
  return (
    <Card>
      <CardHeader>
        <CardTitle>Filtri online (ATS)</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {onReadability && (
          <div className="flex flex-col gap-1">
            <Button
              onClick={onReadability}
              disabled={readabilityPending}
              aria-describedby="ats-un-clic"
            >
              {readabilityPending ? "Controllo…" : "Controlla la leggibilità"}
            </Button>
            <span id="ats-un-clic" className="text-muted-foreground">
              Un clic: impagino il CV a una colonna e lo rileggo come un filtro
              online. Non salva nulla e non usa l'AI.
            </span>
          </div>
        )}
        {pdfCheck && (
          <>
            <h3 className="font-semibold">Leggibilità del PDF</h3>
            <CvAtsCheck check={pdfCheck} />
          </>
        )}
        <label htmlFor="ats-annuncio" className="font-medium">
          Confronta con un annuncio
        </label>
        <select
          id="ats-annuncio"
          className="h-10 rounded-md border bg-background px-2"
          value={choice}
          onChange={(e) => setChoice(e.target.value)}
        >
          <option value="">Scegli un annuncio…</option>
          {(jobs.data ?? []).map((r) => {
            const data = (r.job.data ?? {}) as {
              title?: string
              company?: string
            }
            return (
              <option key={r.job.id} value={r.job.id ?? ""}>
                {[data.title, data.company].filter(Boolean).join(" — ") ||
                  "Annuncio senza titolo"}
              </option>
            )
          })}
          <option value={PASTE}>Incolla il testo di un annuncio…</option>
        </select>
        {choice === PASTE && (
          <textarea
            aria-label="Testo dell'annuncio"
            className="min-h-32 rounded-md border bg-background p-2"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        )}
        <Button
          variant="outline"
          onClick={() => check.mutate()}
          disabled={
            !choice || (choice === PASTE && !text.trim()) || check.isPending
          }
        >
          {check.isPending ? "Controllo…" : "Calcola la corrispondenza"}
        </Button>
        {check.isError && (
          <span className="text-warning">Controllo non riuscito: riprova.</span>
        )}
        {report && (
          <div className="flex flex-col gap-2" data-testid="punteggio-ats">
            <div className="flex justify-between font-semibold">
              <span>Corrispondenza</span>
              <span className="tabular-nums">{report.score}/100</span>
            </div>
            <Progress
              value={report.score}
              aria-label="Corrispondenza con l'annuncio"
            />
            <ul className="text-muted-foreground">
              {Object.entries(report.parts).map(([k, v]) => (
                <li key={k}>
                  {PART_LABEL[k] ?? k}:{" "}
                  {v == null ? "non valutabile" : `${Math.round(v)}/100`}
                </li>
              ))}
            </ul>
            {report.matched.length > 0 && (
              <div>
                <b>Presenti:</b> {report.matched.join(", ")}
              </div>
            )}
            {report.missing.length > 0 && (
              <div className="flex flex-col gap-1">
                <b>Mancanti:</b>
                {report.missing.map((m) => (
                  <div
                    key={m}
                    className="flex items-center justify-between gap-2"
                  >
                    <span>{m}</span>
                    {onKnow && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => onKnow(m)}
                      >
                        Lo so fare
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
            <ul className="ml-4 list-disc">
              {report.tips.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
