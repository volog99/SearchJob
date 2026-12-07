// Testa della finestra (spec indagine §8, punti 1 e 2): soggetti, stima, «Avvia» o «Aggiorna», avanzamento.
// Si sceglie solo la persona: azienda e agenzia entrano sempre (l'API non le spegne).
import { useState } from "react"

import type { InquiryOut, InquiryStartIn } from "@/client"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Progress } from "@/components/ui/progress"
import { dayMonth, SUBJECT_LABELS, siteName } from "./inquiryText"

export default function InquiryHead({
  data,
  refresh,
  pending,
  onStart,
}: {
  data: InquiryOut | null
  refresh: boolean // la stima in attesa è quella di «Aggiorna»
  pending: boolean
  onStart: (body: InquiryStartIn) => void
}) {
  const subjects = data?.subjects ?? []
  const saved = subjects.some(
    (s) => s.kind === "persona" && s.included === true,
  )
  const [choice, setChoice] = useState<boolean | null>(null)
  const person = choice ?? saved
  const status = data?.status
  const waiting = status === "in_attesa_conferma"
  const running = status === "in_corso"
  const changed = person !== saved
  const pasted = (data?.sources ?? []).some(
    (s) => s.detail === "testo incollato",
  )
  const again = !waiting && !changed && Boolean(data) // «Aggiorna»: rifà la raccolta
  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col gap-1 text-sm">
        {subjects.map((s) => (
          <li key={s.kind} className="flex items-center gap-2">
            {s.kind === "persona" && (
              <Checkbox
                id="indaga-persona"
                checked={person}
                disabled={running || pending}
                onCheckedChange={(v) => {
                  setChoice(v === true)
                  // in attesa di conferma si rifà solo la stima: nessuna ricerca parte
                  if (waiting)
                    onStart({
                      include_person: v === true,
                      refresh,
                      confirmed: false,
                    })
                }}
              />
            )}
            <label
              htmlFor={s.kind === "persona" ? "indaga-persona" : undefined}
              className="min-w-0 break-words"
            >
              {SUBJECT_LABELS[s.kind]}: {s.name}
            </label>
          </li>
        ))}
      </ul>
      {data?.updated_at && !waiting && !running && subjects.length > 0 && (
        <p className="text-xs text-muted-foreground">
          Indagine del {dayMonth(data.updated_at)}
        </p>
      )}
      {waiting && data?.estimate && (
        <p className="text-sm">
          Stima: fino a {data.estimate.searches} ricerche, {data.estimate.pages}{" "}
          pagine e {data.estimate.tokens.toLocaleString("it-IT")} token.
        </p>
      )}
      {data?.error && (
        <p role="alert" className="text-sm text-destructive">
          {data.error}
        </p>
      )}
      {running && (
        <>
          <Progress
            value={data?.progress ?? 0}
            label={data?.detail || "Indagine in corso"}
          />
          {(data?.sources ?? [])
            .filter((s) => s.status === "attesa_capo")
            .map((s) => (
              <p
                key={s.site}
                role="alert"
                className="rounded-md bg-warning-soft p-3 text-sm font-medium text-warning"
              >
                {siteName(s.site)} chiede un controllo: risolvilo nella finestra
                del browser che si è aperta, poi la lettura continua da sola.
              </p>
            ))}
        </>
      )}
      {!running && (
        <div className="flex flex-wrap gap-2">
          <Button
            disabled={pending}
            onClick={() =>
              onStart({
                include_person: person,
                refresh: waiting ? refresh : again,
                confirmed: waiting,
              })
            }
          >
            {again ? "Aggiorna" : "Avvia"}
          </Button>
          {pasted && status === "pronta" && (
            <Button
              variant="outline"
              disabled={pending}
              onClick={() =>
                onStart({
                  include_person: saved,
                  refresh: false,
                  confirmed: false,
                })
              }
            >
              Rifai il giudizio
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
