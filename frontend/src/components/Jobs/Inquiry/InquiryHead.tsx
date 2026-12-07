// Testa della finestra (spec indagine §8, punti 1 e 2): soggetti, stima, «Avvia» o «Aggiorna», avanzamento.
// Si sceglie solo la persona: azienda e agenzia entrano sempre (l'API non le spegne).
import { TriangleAlert } from "lucide-react"
import { useState } from "react"

import type { InquiryOut, InquiryStartIn } from "@/client"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Progress, Ring } from "@/components/ui/progress"
import { dayMonth, SUBJECT_LABELS, siteName, sourceKey } from "./inquiryText"

function Estimate({ data }: { data: InquiryOut }) {
  const e = data.estimate
  if (!e) return null
  const tokens = e.tokens.toLocaleString("it-IT")
  return (
    <p className="text-sm">
      {e.searches || e.pages
        ? `Stima: fino a ${e.searches} ricerche, ${e.pages} pagine e ${tokens} token.`
        : `Stima: nessuna nuova ricerca, solo il giudizio (fino a ${tokens} token).`}
    </p>
  )
}

export default function InquiryHead({
  data,
  pending,
  onStart,
}: {
  data: InquiryOut | null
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
  const again = !waiting && !changed && Boolean(data) // «Aggiorna»: rifà la raccolta
  const rejudge = Boolean(data?.stale) && !waiting
  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col gap-1 text-sm">
        {subjects.map((s) => {
          const text = `${SUBJECT_LABELS[s.kind]}: ${s.name}`
          if (s.kind !== "persona")
            return (
              <li key={s.kind} className="break-words">
                {text}
              </li>
            )
          return (
            <li key={s.kind} className="flex items-start gap-2">
              <Checkbox
                id="indaga-persona"
                className="mt-0.5"
                aria-describedby="indaga-persona-perche"
                checked={person}
                disabled={running || pending}
                onCheckedChange={(v) => {
                  setChoice(v === true)
                  // in attesa di conferma si rifà solo la stima: nessuna ricerca parte
                  if (waiting)
                    onStart({
                      include_person: v === true,
                      refresh: false,
                      confirmed: false,
                    })
                }}
              />
              <div className="min-w-0 break-words">
                <label htmlFor="indaga-persona">{text}</label>
                <p
                  id="indaga-persona-perche"
                  className="text-xs text-muted-foreground"
                >
                  Spento di serie perché è una persona: accendilo se vuoi
                  cercare anche il suo nome.
                </p>
              </div>
            </li>
          )
        })}
      </ul>
      {data?.updated_at && !waiting && !running && subjects.length > 0 && (
        <p className="text-xs text-muted-foreground">
          Indagine del {dayMonth(data.updated_at)}
        </p>
      )}
      {waiting && data && <Estimate data={data} />}
      {data?.error && (
        <p role="alert" className="text-sm text-destructive">
          {data.error}
        </p>
      )}
      {running && (
        <>
          <div aria-live="polite">
            <Progress
              value={data?.progress ?? 0}
              label={data?.detail || "Indagine in corso"}
            />
          </div>
          {(data?.sources ?? [])
            .filter((s) => s.status === "attesa_capo")
            .map((s) => (
              <div
                key={sourceKey(s)}
                role="alert"
                className="flex items-start gap-2 rounded-md border-l-[3px] border-warning bg-warning-soft p-3 text-sm text-warning"
              >
                <TriangleAlert
                  className="mt-0.5 size-4 shrink-0"
                  aria-hidden="true"
                />
                <p>
                  <strong>{siteName(s.site)} chiede un controllo:</strong>{" "}
                  risolvilo entro 3 minuti nella finestra del browser che si è
                  aperta, poi la lettura continua da sola. Se non fai in tempo
                  la fonte risulta bloccata e potrai incollare il testo.
                </p>
              </div>
            ))}
        </>
      )}
      {rejudge && (
        <p role="status" className="text-sm">
          Hai aggiunto del testo: premi «Rifai il giudizio» per tenerne conto.
        </p>
      )}
      {pending && (
        <p role="status" className="flex items-center gap-2 text-sm">
          <Ring aria-label="Avvio" /> Avvio…
        </p>
      )}
      {!running && (
        <div className="flex flex-wrap gap-2">
          {rejudge && (
            <Button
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
          <Button
            variant={rejudge ? "outline" : "default"}
            disabled={pending}
            onClick={() =>
              // in attesa di conferma il server ricorda se era un «Aggiorna»
              onStart({
                include_person: person,
                refresh: again,
                confirmed: waiting,
              })
            }
          >
            {again ? "Aggiorna" : "Avvia"}
          </Button>
        </div>
      )}
    </div>
  )
}
