// «Rafforza il CV» (spec Fase 11 §F): l'AI fa al massimo 6 domande sulle esperienze vaghe; con le risposte scrive
// punti nuovi solo con quei fatti, che si accettano o rifiutano uno per esperienza.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import {
  CvService,
  type EnrichResult,
  type Profile,
  ProposalsService,
  type Question,
} from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export default function EnrichDialog({
  profileId,
  beforeStart,
  onAccepted,
}: {
  profileId: string
  beforeStart: () => Promise<void>
  onAccepted: (profile: Profile) => void
}) {
  const { showErrorToast } = useCustomToast()
  const cost = useAiCost("rafforza_cv", 2) // domande + punti
  const [open, setOpen] = useState(false)
  const [replies, setReplies] = useState<Record<number, string>>({})
  const [done, setDone] = useState<Record<string, string>>({})
  const path = { profile_id: profileId }
  const questions = useMutation({
    mutationFn: async (): Promise<Question[]> => {
      await beforeStart()
      return CvService.enrichQuestions({ path }).then((r) => r.data)
    },
    onError: handleError.bind(showErrorToast),
  })
  const points = useMutation({
    mutationFn: (): Promise<EnrichResult> =>
      CvService.enrichPoints({
        path,
        body: {
          answers: (questions.data ?? []).map((q, i) => ({
            esperienza: q.esperienza,
            domanda: q.domanda,
            risposta: replies[i] ?? "",
          })),
        },
      }).then((r) => r.data),
    onError: handleError.bind(showErrorToast),
  })
  const decide = useMutation({
    mutationFn: async ({ id, ok }: { id: string; ok: boolean }) => {
      if (ok) {
        const profile = await ProposalsService.accept({
          path: { proposal_id: id },
        })
        onAccepted(profile.data)
      } else await ProposalsService.reject({ path: { proposal_id: id } })
      setDone((d) => ({ ...d, [id]: ok ? "aggiunti" : "scartati" }))
    },
    onError: handleError.bind(showErrorToast),
  })
  const start = () => {
    setOpen(true)
    setReplies({})
    setDone({})
    points.reset()
    questions.mutate()
  }
  const list = questions.data ?? []
  return (
    <>
      <Button
        variant="outline"
        className="h-auto min-h-9 whitespace-normal"
        onClick={start}
      >
        Rafforza il CV: fino a 6 domande ({cost || "usa l'AI"})
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Rafforza il CV</DialogTitle>
            <DialogDescription>
              Rispondi solo con fatti veri: numeri, mezzi, risultati. I punti
              nuovi usano solo le tue risposte e li accetti tu.
            </DialogDescription>
          </DialogHeader>
          {questions.isPending && (
            <p className="text-sm">Leggo le esperienze…</p>
          )}
          {questions.isSuccess && list.length === 0 && (
            <p className="text-sm">
              Le esperienze sono già concrete (o non ce ne sono): nessuna
              domanda.
            </p>
          )}
          {!points.data &&
            list.map((q, i) => (
              <div
                key={`${q.esperienza}-${i}`}
                className="flex flex-col gap-1 text-sm"
              >
                <span className="text-muted-foreground">{q.titolo}</span>
                <label htmlFor={`risposta-${i}`} className="font-medium">
                  {q.domanda}
                </label>
                <Input
                  id={`risposta-${i}`}
                  placeholder={q.esempio ?? ""}
                  value={replies[i] ?? ""}
                  onChange={(e) =>
                    setReplies((r) => ({ ...r, [i]: e.target.value }))
                  }
                />
              </div>
            ))}
          {points.data && (
            <div
              className="flex flex-col gap-3 text-sm"
              data-testid="punti-nuovi"
            >
              {points.data.proposals.length === 0 && (
                <p>
                  Nessun punto nuovo: le risposte non aggiungevano fatti da
                  usare.
                </p>
              )}
              {points.data.proposals.map((p) => {
                const value = (p.patch as { value: { highlights: string[] } })
                  .value
                return (
                  <div key={p.id} className="rounded-md border p-2">
                    <ul className="ml-4 list-disc">
                      {value.highlights.map((h) => (
                        <li key={h}>{h}</li>
                      ))}
                    </ul>
                    {done[p.id ?? ""] ? (
                      <p className="mt-1 text-muted-foreground">
                        Punti {done[p.id ?? ""]}.
                      </p>
                    ) : (
                      <div className="mt-2 flex gap-2">
                        <Button
                          size="sm"
                          disabled={decide.isPending}
                          onClick={() =>
                            decide.mutate({ id: p.id ?? "", ok: true })
                          }
                        >
                          Accetta
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={decide.isPending}
                          onClick={() =>
                            decide.mutate({ id: p.id ?? "", ok: false })
                          }
                        >
                          Rifiuta
                        </Button>
                      </div>
                    )}
                  </div>
                )
              })}
              {points.data.discarded > 0 && (
                <p className="text-muted-foreground">
                  {points.data.discarded} punti scartati: contenevano fatti che
                  non hai scritto.
                </p>
              )}
            </div>
          )}
          <DialogFooter>
            {list.length > 0 && !points.data && (
              <Button
                disabled={
                  points.isPending ||
                  !Object.values(replies).some((r) => r.trim())
                }
                onClick={() => points.mutate()}
              >
                {points.isPending ? "Scrivo i punti…" : "Scrivi i punti nuovi"}
              </Button>
            )}
            <Button variant="outline" onClick={() => setOpen(false)}>
              Chiudi
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
