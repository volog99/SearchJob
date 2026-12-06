// Pagina del colloquio (prototipo `P.colloquio`, R8b): testata con data e azioni, tipo di colloquio, domande probabili,
// colonna con ciò che serve e, in fondo, «Dopo: com'è andata?» con l'esito, che finisce nel Registro delle attività.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { CalendarPlus } from "lucide-react"
import { useState } from "react"

import {
  type ApplicationOut,
  ApplicationsService,
  OffersService,
} from "@/client"
import InterviewSimulation from "@/components/Assistant/InterviewSimulation"
import PageHeader from "@/components/Common/PageHeader"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate, formatWhen } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import Debrief from "./Debrief"
import { downloadIcs } from "./downloadIcs"
import InterviewPrep, { PrepareHere, useInterviewPrep } from "./InterviewPrep"
import { KINDS, kindLine, OUTCOMES } from "./interview"

const Box = ({
  title,
  children,
  id,
}: {
  title: string
  children: React.ReactNode
  id?: string
}) => (
  <section aria-labelledby={id} className="rounded-[10px] border bg-card p-4">
    <h2 id={id} className="mb-2 font-semibold">
      {title}
    </h2>
    {children}
  </section>
)

export default function InterviewPage({
  app,
  profileId,
}: {
  app: ApplicationOut
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const prep = useInterviewPrep(app.id)
  const contacts = useQuery({
    queryKey: [K.offerContacts, app.id],
    queryFn: () =>
      OffersService.offerContacts({ path: { application_id: app.id } }).then(
        (r) => r.data,
      ),
  })
  const callers = contacts.data ?? []
  const [why, setWhy] = useState(app.interview_kind_why ?? "")
  const [notes, setNotes] = useState(app.interview_notes ?? "")
  const save = useMutation({
    mutationFn: (body: {
      kind?: ApplicationOut["interview_kind"]
      outcome?: ApplicationOut["interview_outcome"]
      kind_why?: string | null
      notes?: string | null
      done?: string
    }) => {
      const { done: _done, ...rest } = body
      return ApplicationsService.setInterviewDetails({
        path: { application_id: app.id },
        body: {
          kind: app.interview_kind,
          kind_why: app.interview_kind_why,
          outcome: app.interview_outcome,
          notes: app.interview_notes,
          ...rest,
        } as never,
      })
    },
    onSuccess: (_r, v) => v.done && showSuccessToast(v.done),
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.journal, profileId] })
    },
  })
  const when = app.interview_at ? formatWhen(app.interview_at) : null
  const line = kindLine(app.interview_kind, app.interview_kind_why)
  const lacune = prep.data?.lacune ?? []
  const questionsToAsk = prep.data?.stipendio?.domande ?? []
  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        className="mb-0"
        title={`Colloquio con ${app.company ?? "l'azienda"}`}
        subtitle={[
          when ?? "data da fissare",
          app.interview_location,
          app.title,
          app.sent_at
            ? `candidatura del ${formatDate(app.sent_at)}`
            : undefined,
        ]
          .filter(Boolean)
          .join(" · ")}
        actions={
          <>
            <InterviewSimulation
              appId={app.id}
              label="Simula 10 minuti"
              size="default"
            />
            <Button
              variant="outline"
              disabled={!app.interview_at}
              onClick={() => downloadIcs(app)}
              aria-describedby={app.interview_at ? undefined : "senza-data"}
            >
              <CalendarPlus aria-hidden="true" />
              Aggiungi al calendario
            </Button>
            <Button variant="outline" asChild>
              <Link to="/annunci" search={{ annuncio: app.job_id }}>
                Copia dell'annuncio
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/candidature" search={{ app: app.id }}>
                Candidatura
              </Link>
            </Button>
          </>
        }
      />
      {!app.interview_at && (
        <p id="senza-data" className="text-[13px] text-muted-foreground">
          Il colloquio non ha ancora una data: scrivila nella candidatura e
          potrai aggiungerlo al calendario.
        </p>
      )}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-4">
          <Box title="Tipo di colloquio" id="tipo-colloquio">
            <div
              role="radiogroup"
              aria-labelledby="tipo-colloquio"
              className="inline-flex max-w-full flex-wrap overflow-hidden rounded-md border"
            >
              {KINDS.map(([value, label]) => (
                <Button
                  key={value}
                  type="button"
                  role="radio"
                  size="sm"
                  className="rounded-none border-0"
                  aria-checked={app.interview_kind === value}
                  variant={app.interview_kind === value ? "default" : "outline"}
                  disabled={save.isPending}
                  onClick={() =>
                    save.mutate({
                      kind: app.interview_kind === value ? null : value,
                      kind_why: app.interview_kind === value ? null : why,
                    })
                  }
                >
                  {label}
                </Button>
              ))}
            </div>
            {app.interview_kind ? (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <p className="text-[13px] text-foreground-secondary">{line}</p>
                <label className="sr-only" htmlFor="motivo-tipo">
                  Perché questo tipo
                </label>
                <input
                  id="motivo-tipo"
                  value={why}
                  maxLength={300}
                  placeholder="Perché (facoltativo)"
                  onChange={(e) => setWhy(e.target.value)}
                  onBlur={() =>
                    why !== (app.interview_kind_why ?? "") &&
                    save.mutate({ kind_why: why })
                  }
                  className="border-input bg-background h-8 min-w-48 flex-1 rounded-md border px-2 text-sm"
                />
              </div>
            ) : (
              <p className="mt-3 text-[13px] text-muted-foreground">
                Scegli il tipo: cambia come ti prepari. Non lo indovino io.
              </p>
            )}
          </Box>
          <InterviewPrep prep={prep} />
          <Box title="Dopo: com'è andata?" id="dopo">
            <div
              role="radiogroup"
              aria-labelledby="dopo"
              className="flex flex-wrap gap-2"
            >
              {OUTCOMES.map(([value, label]) => (
                <Button
                  key={value}
                  type="button"
                  role="radio"
                  size="sm"
                  aria-checked={app.interview_outcome === value}
                  variant={
                    app.interview_outcome === value ? "default" : "outline"
                  }
                  disabled={save.isPending}
                  onClick={() =>
                    save.mutate({
                      outcome: app.interview_outcome === value ? null : value,
                    })
                  }
                >
                  {label}
                </Button>
              ))}
            </div>
            <label
              htmlFor="note-colloquio"
              className="mt-3 block text-sm font-medium"
            >
              Note sul colloquio
            </label>
            <textarea
              id="note-colloquio"
              rows={3}
              maxLength={4000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="border-input bg-background mt-1 w-full rounded-md border p-2 text-sm"
            />
            <Button
              className="mt-2"
              disabled={save.isPending}
              onClick={() =>
                save.mutate({
                  notes,
                  done: "Esito e note salvati nella candidatura",
                })
              }
            >
              Salva nella candidatura
            </Button>
          </Box>
          <Debrief appId={app.id} profileId={profileId} />
        </div>
        <div className="flex min-w-0 flex-col gap-4">
          <Box title="Chi chiama">
            {callers.length > 0 ? (
              <ul className="grid gap-2 text-sm">
                {callers.map((c) => (
                  <li key={c.id} className="[overflow-wrap:anywhere]">
                    <b className="font-medium">{c.name}</b>
                    <br />
                    {c.email && (
                      <a
                        href={`mailto:${c.email}`}
                        className="underline underline-offset-4"
                      >
                        {c.email}
                      </a>
                    )}
                    {c.phone && (
                      <>
                        {" · "}
                        <a
                          href={`tel:${c.phone}`}
                          className="underline underline-offset-4"
                        >
                          {c.phone}
                        </a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : app.recipient ? (
              <p className="[overflow-wrap:anywhere]">{app.recipient}</p>
            ) : (
              <p className="text-[13px] text-muted-foreground">
                Nessun contatto indicato nell'annuncio.
              </p>
            )}
          </Box>
          <Box title="Da chiarire">
            {lacune.length > 0 ? (
              <ul className="ml-4 list-disc text-sm">
                {lacune.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            ) : (
              <PrepareHere
                prep={prep}
                what="Niente per ora: preparo cosa chiedere prima."
              />
            )}
          </Box>
          <Box title="Domande da fare tu">
            {questionsToAsk.length > 0 ? (
              <ul className="ml-4 list-disc text-sm">
                {questionsToAsk.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            ) : (
              <PrepareHere
                prep={prep}
                what="Le preparo dall'annuncio e dallo stipendio."
              />
            )}
          </Box>
          <Box title="A portata di mano">
            {app.attachments.length > 0 ? (
              <ul className="ml-4 list-disc text-sm">
                {app.attachments.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            ) : (
              <p className="text-[13px] text-muted-foreground">
                Nessun file inviato con questa candidatura.
              </p>
            )}
            <p className="mt-2 text-[13px] text-muted-foreground">
              Il CV inviato è quello sopra; i tuoi attestati stanno in{" "}
              <Link to="/profilo" className="underline underline-offset-4">
                Profilo
              </Link>
              .
            </p>
          </Box>
        </div>
      </div>
    </div>
  )
}
