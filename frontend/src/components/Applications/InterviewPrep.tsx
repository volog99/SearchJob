// Preparazione al colloquio (prototipo `P.colloquio`, R8b): le «Domande probabili» numerate con spunto e fonte, e le
// note per la colonna destra («Da chiarire», «Domande da fare tu»). La scheda la prepara l'AI col pulsante «Prepara»;
// le risposte vengono dalla Banca risposte dell'utente, mai inventate.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { ApplicationsService } from "@/client"
import AiCost, { useAiReady } from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

export type Prep = {
  azienda?: { cosa_fa?: string | null }
  domande?: {
    domanda: string
    perche: string
    traccia?: string | null
    storia?: string | null
  }[]
  punti_forti?: string[]
  lacune?: string[]
  stipendio?: { domande: string[]; nota: string }
}

export function useInterviewPrep(appId: string) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const prep = useQuery({
    queryKey: [K.prep, appId],
    queryFn: () =>
      ApplicationsService.readInterviewPrep({
        path: { application_id: appId },
      }).then((r) => r.data),
  })
  const make = useMutation({
    mutationFn: async () => {
      const res = await ApplicationsService.requestInterviewPrep({
        path: { application_id: appId },
      })
      await waitTask(res.data.id ?? "", { label: "La preparazione" })
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.prep, appId] }),
  })
  return {
    data: (prep.data?.data ?? null) as Prep | null,
    loading: prep.isPending,
    error: prep.isError ? prep.error : null,
    refetch: prep.refetch,
    make,
  }
}

/** «Fonte: …» di una domanda: la storia della Banca risposte, oppure «stima» quando manca. */
export const sourceOf = (d: { storia?: string | null }) =>
  d.storia ? `Fonte: Banca risposte · ${d.storia}` : null

/** Senza AI il pulsante «Prepara» non serve: si dice cosa manca e si porta all'impostazione giusta. */
export function NoAi() {
  return (
    <p className="text-[13px] text-muted-foreground" data-testid="senza-ai">
      Serve un'AI collegata per prepararlo.{" "}
      <Link
        to="/settings/$section"
        params={{ section: "ai" }}
        className="underline underline-offset-4"
      >
        Collega un'AI
      </Link>
    </p>
  )
}

/** «Prepara» dentro un riquadro vuoto; senza AI c'è la strada per collegarla. */
export function PrepareHere({
  prep,
  what,
}: {
  prep: ReturnType<typeof useInterviewPrep>
  what: string
}) {
  const ready = useAiReady("coach_colloquio")
  if (!ready) return <NoAi />
  return (
    <div className="flex flex-wrap items-center gap-2">
      <p className="text-[13px] text-muted-foreground">{what}</p>
      <Button
        size="sm"
        variant="outline"
        onClick={() => prep.make.mutate()}
        disabled={prep.make.isPending}
      >
        {prep.make.isPending ? "Preparo…" : "Prepara"}
      </Button>
    </div>
  )
}

export default function InterviewPrep({
  prep,
}: {
  prep: ReturnType<typeof useInterviewPrep>
}) {
  const { data, make } = prep
  const ready = useAiReady("coach_colloquio")
  const questions = data?.domande ?? []
  return (
    <section
      aria-labelledby="domande-probabili"
      className="rounded-[10px] border bg-card"
    >
      <div className="flex flex-wrap items-center gap-2 border-b p-4">
        <div className="min-w-0 flex-1">
          <h2 id="domande-probabili" className="font-semibold">
            Domande probabili{" "}
            <span className="font-mono text-muted-foreground">
              {questions.length}
            </span>
          </h2>
          <p className="text-[13px] text-muted-foreground">
            Le risposte vengono dalla tua{" "}
            <Link to="/profilo" className="underline underline-offset-4">
              Banca risposte
            </Link>
            : non ne invento.
          </p>
        </div>
        {ready && (
          <>
            <Button
              size="sm"
              variant="outline"
              onClick={() => make.mutate()}
              disabled={make.isPending}
            >
              {make.isPending ? "Preparo…" : data ? "Rigenera" : "Prepara"}
            </Button>
            <AiCost aiRole="coach_colloquio" />
          </>
        )}
      </div>
      {prep.error ? (
        <p className="p-4 text-sm text-muted-foreground">
          Non riesco a leggere la preparazione.{" "}
          <button
            type="button"
            className="underline underline-offset-4"
            onClick={() => prep.refetch()}
          >
            Riprova
          </button>
        </p>
      ) : questions.length === 0 ? (
        <div className="grid gap-2 p-4 text-sm text-muted-foreground">
          {prep.loading ? (
            "Carico…"
          ) : ready ? (
            "Nessuna domanda ancora. Premi «Prepara»: le preparo dall'annuncio e dalla tua scheda."
          ) : (
            <>
              <NoAi />
              <p>
                Intanto scrivi le tue risposte nella{" "}
                <Link to="/profilo" className="underline underline-offset-4">
                  Banca risposte
                </Link>
                : serviranno alle domande.
              </p>
            </>
          )}
        </div>
      ) : (
        <ol className="divide-y divide-row-divider">
          {questions.map((d, i) => (
            <li key={d.domanda} className="flex gap-3 p-4">
              <span className="w-5 flex-none font-mono text-muted-foreground">
                {i + 1}
              </span>
              <div className="min-w-0 flex-1">
                <b className="font-medium">{d.domanda}</b>
                <p className="text-[13px] text-muted-foreground">{d.perche}</p>
                {d.traccia && <p className="mt-1">Spunto: {d.traccia}</p>}
                {sourceOf(d) ? (
                  <p className="mt-1 text-[13px] text-foreground-secondary">
                    {sourceOf(d)}
                  </p>
                ) : (
                  <p className="mt-1 text-[13px] text-muted-foreground">
                    Fonte: stima dallo spunto. Nessuna risposta tua per questa
                    domanda: scrivila con le tue parole in «Modifica».
                  </p>
                )}
                <Link
                  to="/profilo"
                  className="mt-1 inline-block text-[13px] underline underline-offset-4"
                >
                  Modifica
                </Link>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
