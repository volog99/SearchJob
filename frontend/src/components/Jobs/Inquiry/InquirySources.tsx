// «Fonti consultate» (spec indagine §8, punto 5) e «Incolla il testo» per quelle bloccate (§6.3).
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import {
  type InquiryOut,
  InquiryService,
  type SourceStatus,
  type SubjectOut,
} from "@/client"
import { Button } from "@/components/ui/button"
import { Ring } from "@/components/ui/progress"
import { errorText } from "@/lib/errorText"
import {
  SOURCE_LABELS,
  SUBJECT_LABELS,
  siteName,
  sourceKey,
  webUrl,
} from "./inquiryText"

const PASTE_MAX = 4000

function PasteForm({
  jobId,
  source,
  subjects,
  onDone,
}: {
  jobId: string
  source: SourceStatus
  subjects: SubjectOut[]
  onDone: (data: InquiryOut) => void
}) {
  const [text, setText] = useState("")
  const [cut, setCut] = useState(false)
  const [subject, setSubject] = useState(subjects[0]?.kind ?? "azienda")
  const paste = useMutation({
    mutationFn: () =>
      InquiryService.pasteIntoInquiry({
        path: { job_id: jobId },
        body: { site: source.site, url: source.url, text, subject },
      }).then((r) => r.data),
    onSuccess: onDone,
    meta: { errorToast: false }, // l'errore resta sotto questa fonte
  })
  return (
    <div className="flex flex-col gap-2 pt-2">
      <p className="text-xs text-muted-foreground">
        Apri la pagina nel tuo browser, copia ciò che vedi e incollalo qui.
      </p>
      {subjects.length > 1 && (
        <label className="flex items-center gap-2 text-sm">
          Riguarda
          <select
            className="rounded-md border bg-background px-2 py-1"
            value={subject}
            onChange={(e) => setSubject(e.target.value as SubjectOut["kind"])}
          >
            {subjects.map((s) => (
              <option key={s.kind} value={s.kind}>
                {SUBJECT_LABELS[s.kind]}: {s.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <textarea
        aria-label={`Testo copiato da ${siteName(source.site)}`}
        className="min-h-24 rounded-md border bg-background p-2 text-sm"
        value={text}
        onChange={(e) => {
          // niente `maxLength`: taglierebbe in silenzio
          setCut(e.target.value.length > PASTE_MAX)
          setText(e.target.value.slice(0, PASTE_MAX))
        }}
      />
      <p className="text-xs text-muted-foreground">
        {`${text.length} / ${PASTE_MAX} caratteri`}
      </p>
      {cut && (
        <p role="status" className="text-xs text-warning">
          {`Il testo era più lungo: ho tenuto solo i primi ${PASTE_MAX} caratteri.`}
        </p>
      )}
      <Button
        size="sm"
        className="self-start"
        disabled={!text.trim() || paste.isPending}
        onClick={() => paste.mutate()}
      >
        {paste.isPending && <Ring aria-label="Aggiungo" />}
        {paste.isPending ? "Aggiungo…" : "Aggiungi alle prove"}
      </Button>
      {paste.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(paste.error)}
        </p>
      )}
    </div>
  )
}

export default function InquirySources({
  jobId,
  data,
  onPasted,
}: {
  jobId: string
  data: InquiryOut
  onPasted: (data: InquiryOut) => void
}) {
  const [pasting, setPasting] = useState<string | null>(null)
  const sources = data.sources ?? []
  if (!sources.length) return null
  // si incolla solo a lavoro finito (§6.3): prima il server rifiuta
  const canPaste = data.status === "pronta" || data.status === "errore"
  const subjects = (data.subjects ?? []).filter((s) => s.included !== false)
  return (
    <section aria-labelledby="fonti" className="flex flex-col gap-2">
      <h3 id="fonti" className="text-sm font-semibold">
        Fonti consultate
      </h3>
      <table className="w-full text-sm">
        <thead className="sr-only">
          <tr>
            <th>Sito</th>
            <th>Stato</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {sources.map((s) => (
            <tr key={sourceKey(s)} className="align-top">
              <td className="py-1 pr-3 break-words" title={s.site}>
                {siteName(s.site)}
              </td>
              <td className="py-1">
                <span
                  className={
                    s.status === "bloccata" || s.status === "errore"
                      ? "text-warning"
                      : "text-muted-foreground"
                  }
                >
                  {SOURCE_LABELS[s.status]}
                  {s.detail ? ` (${s.detail})` : ""}
                </span>
                {s.status === "bloccata" && (
                  <div className="flex flex-wrap items-center gap-2">
                    {webUrl(s.url) && (
                      <a
                        href={webUrl(s.url)}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-info underline"
                      >
                        Apri la pagina
                      </a>
                    )}
                    {canPaste && (
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-expanded={pasting === sourceKey(s)}
                        onClick={() =>
                          setPasting(
                            pasting === sourceKey(s) ? null : sourceKey(s),
                          )
                        }
                      >
                        Incolla il testo
                      </Button>
                    )}
                  </div>
                )}
                {canPaste && pasting === sourceKey(s) && (
                  <PasteForm
                    jobId={jobId}
                    source={s}
                    subjects={subjects}
                    onDone={(next) => {
                      setPasting(null)
                      onPasted(next)
                    }}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
