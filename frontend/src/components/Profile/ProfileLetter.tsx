// Lettera di presentazione nel profilo (spec Fase 9 §5): generale, aggiornata da sola, adattabile a un annuncio.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Copy, Download, Loader2 } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { JobsService, LettersService } from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { runDownload, saveBlob } from "@/lib/download"
import { keepDraft } from "@/lib/drafts"
import { K, profileKey } from "@/lib/queryKeys"

const euro = (v: number) =>
  new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(
    v,
  )

function downloadPdf(id: string) {
  return runDownload(`lettera:${id}`, async () => {
    const res = await LettersService.pdf({
      path: { letter_id: id },
      responseType: "blob",
    })
    saveBlob(res.data, "Lettera_di_presentazione.pdf")
  })
}

function Busy({ label }: { label: string }) {
  return (
    <span className="flex items-center gap-2 text-sm text-muted-foreground">
      <Loader2 className="size-4 animate-spin" aria-hidden /> {label}
    </span>
  )
}

export default function ProfileLetter({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const key = profileKey(profileId, "letter")
  const poll = useBusyPoll(10000) // solo mentre lavora qualcosa (P4)
  const state = useQuery({
    queryKey: key,
    queryFn: () =>
      LettersService.state({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    refetchInterval: poll, // si accorge della lettera riscritta da sola
  })
  const jobs = useQuery({
    queryKey: [K.jobs, profileId],
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const letter = state.data?.letter
  const [text, setText] = useState("")
  const [jobId, setJobId] = useState("")
  const server = useRef<string | null>(null) // ultimo testo letto dal server
  useEffect(() => {
    // il testo modificato e non salvato non si sovrascrive con la rilettura (F13)
    const next = letter?.text ?? ""
    const before = server.current // letto ora: l'aggiornamento di stato gira dopo (regola 242)
    setText((cur) => keepDraft(cur, before ?? cur, next))
    server.current = next
  }, [letter?.text])
  const refresh = () => queryClient.invalidateQueries({ queryKey: key })
  const generate = useMutation({
    mutationFn: () =>
      LettersService.generate({ path: { profile_id: profileId } }),
    onSuccess: () => {
      server.current = null // lettera riscritta su richiesta: il testo nuovo sostituisce la bozza
    },
    onSettled: refresh,
  })
  const save = useMutation({
    mutationFn: () =>
      LettersService.edit({ path: { profile_id: profileId }, body: { text } }),
    onSuccess: () => showSuccessToast("Lettera salvata"),
    onSettled: refresh,
  })
  const adapt = useMutation({
    mutationFn: () =>
      LettersService.adapt({
        path: { profile_id: profileId },
        body: { job_id: jobId },
      }),
    onSettled: refresh,
  })
  const estimate = useAiCost("copywriter")
  const cost = estimate || euro(state.data?.estimate_eur ?? 0.01)
  const copy = (value: string) =>
    navigator.clipboard
      ?.writeText(value)
      .then(() => showSuccessToast("Lettera copiata"))
  const titleOf = (id?: string | null) => {
    const row = (jobs.data ?? []).find((r) => r.job.id === id)
    const data = (row?.job.data ?? {}) as { title?: string; company?: string }
    return [data.title, data.company].filter(Boolean).join(" — ") || "annuncio"
  }
  return (
    <Card data-testid="lettera-profilo">
      <CardHeader>
        <CardTitle>Lettera di presentazione</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {!state.data?.has_data && !letter && (
          <p className="text-sm text-muted-foreground">
            Carica un documento o compila la scheda: la lettera si scrive da
            sola quando ci sono dati utili.
          </p>
        )}
        {state.data?.has_data && !letter && !generate.isPending && (
          <Button
            disabled={generate.isPending}
            className="self-start"
            onClick={() => generate.mutate()}
          >
            Scrivi la lettera (costo stimato {cost})
          </Button>
        )}
        {generate.isPending && <Busy label="Scrivo la lettera…" />}
        {letter && (
          <>
            <textarea
              aria-label="Testo della lettera"
              className="min-h-48 rounded-md border bg-background p-3 text-sm"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            {state.data?.outdated && (
              <div className="flex flex-wrap items-center gap-2 text-sm text-warning">
                {letter.edited
                  ? "Ci sono dati nuovi nel profilo: la lettera modificata da te non si cambia da sola."
                  : state.data.cap_reached
                    ? "Ci sono dati nuovi, ma il tetto mensile dell'AI automatica è raggiunto."
                    : "Ci sono dati nuovi: la lettera si aggiorna da sola tra poco."}
                {(letter.edited || state.data.cap_reached) && (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={generate.isPending}
                    onClick={() => generate.mutate()}
                  >
                    Rigenera (costo stimato {cost})
                  </Button>
                )}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Button
                disabled={save.isPending || text === letter.text}
                onClick={() => save.mutate()}
              >
                Salva modifiche
              </Button>
              <Button variant="outline" onClick={() => copy(text)}>
                <Copy className="size-4" /> Copia
              </Button>
              <Button
                variant="outline"
                onClick={() => downloadPdf(letter.id ?? "")}
              >
                <Download className="size-4" /> Scarica PDF
              </Button>
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t pt-3">
              <label htmlFor="adatta-annuncio" className="text-sm font-medium">
                Adatta a un annuncio
              </label>
              <select
                id="adatta-annuncio"
                className="h-9 max-w-80 rounded-md border bg-background px-2 text-sm"
                value={jobId}
                onChange={(e) => setJobId(e.target.value)}
              >
                <option value="">Scegli un annuncio salvato…</option>
                {(jobs.data ?? []).map((r) => (
                  <option key={r.job.id} value={r.job.id ?? ""}>
                    {titleOf(r.job.id)}
                  </option>
                ))}
              </select>
              <Button
                variant="outline"
                disabled={!jobId || adapt.isPending}
                onClick={() => adapt.mutate()}
              >
                Adatta (costo stimato {cost})
              </Button>
              {adapt.isPending && <Busy label="Adatto la lettera…" />}
            </div>
            {(state.data?.adapted ?? []).map((a) => (
              <details key={a.id} className="rounded-md border p-2 text-sm">
                <summary className="cursor-pointer font-medium">
                  Per: {titleOf(a.job_id)}
                </summary>
                <p className="mt-2 whitespace-pre-wrap">{a.text}</p>
                <div className="mt-2 flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => copy(a.text ?? "")}
                  >
                    <Copy className="size-4" /> Copia
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => downloadPdf(a.id ?? "")}
                  >
                    <Download className="size-4" /> Scarica PDF
                  </Button>
                </div>
              </details>
            ))}
          </>
        )}
      </CardContent>
    </Card>
  )
}
