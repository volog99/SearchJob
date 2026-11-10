import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { DevmodeService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"

const LABELS: Record<string, string> = {
  in_corso: "in corso",
  pronta: "pronta",
  test_rossi: "test non superati",
  errore: "errore",
  applicata: "applicata",
  scartata: "scartata",
  annullata: "annullata",
}

function errorText(e: unknown) {
  return (
    (e as { body?: { detail?: string } })?.body?.detail ??
    "Operazione non riuscita"
  )
}

/** Modalità sviluppatore: richieste di modifica, esito dei test, Applica (manuale), Scarta, Annulla. */
export default function DevChanges() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [task, setTask] = useState("")
  const [open, setOpen] = useState<string | null>(null)
  const list = useQuery({
    queryKey: ["dev-changes"],
    queryFn: () => DevmodeService.listChanges().then((r) => r.data),
    refetchInterval: (q) =>
      (q.state.data ?? []).some((c) => c.status === "in_corso") ? 3000 : false,
  })
  const detail = useQuery({
    queryKey: ["dev-change", open],
    queryFn: () =>
      DevmodeService.readChange({ path: { change_id: open ?? "" } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(open),
  })
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["dev-changes"] })
  const create = useMutation({
    mutationFn: () => DevmodeService.createChange({ body: { task } }),
    onSuccess: () => {
      setTask("")
      showSuccessToast(
        "Richiesta inviata: l'agente lavora su una copia separata",
      )
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  const act = useMutation({
    mutationFn: ({
      id,
      action,
    }: {
      id: string
      action: "apply" | "undo" | "discard"
    }) => {
      const path = { change_id: id }
      if (action === "apply") return DevmodeService.applyChange({ path })
      if (action === "undo") return DevmodeService.undoChange({ path })
      return DevmodeService.discardChange({ path })
    },
    onSuccess: (r, v) => {
      const restarting = Boolean(
        (r?.data as { restarting?: boolean } | undefined)?.restarting,
      )
      const after = restarting
        ? "l'app si sta riavviando"
        : "riavvia SearchJob (scripts/avvio.sh) per usarla"
      showSuccessToast(
        v.action === "apply"
          ? `Applicata: ${after}`
          : v.action === "undo"
            ? `Annullata: ${after}`
            : "Modifica scartata",
      )
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: refresh,
  })
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p className="text-muted-foreground">
        L'agente modifica una copia separata dell'app ed esegue i test. Non
        legge i tuoi dati né la cassaforte e non pubblica nulla. Tu decidi se
        applicare; puoi sempre annullare.
      </p>
      <textarea
        aria-label="Cosa vuoi cambiare?"
        placeholder="Es.: nella pagina Annunci mostra la città accanto al titolo"
        className="min-h-20 rounded-md border bg-transparent p-2"
        value={task}
        maxLength={4000}
        onChange={(e) => setTask(e.target.value)}
      />
      <Button
        size="sm"
        className="self-start"
        disabled={task.trim().length < 5 || create.isPending}
        onClick={() => create.mutate()}
      >
        Chiedi la modifica
      </Button>
      {(list.data ?? []).map((c) => (
        <div key={c.id} className="flex flex-col gap-2 rounded-md border p-2">
          <div className="flex items-center gap-2">
            <Badge
              variant={
                c.status === "pronta" || c.status === "applicata"
                  ? "secondary"
                  : "outline"
              }
            >
              {LABELS[c.status] ?? c.status}
            </Badge>
            <span className="line-clamp-2">{c.task}</span>
          </div>
          {c.reason && <p className="text-destructive">{c.reason}</p>}
          {!!c.files.length && <p>File: {c.files.join(", ")}</p>}
          {c.status !== "in_corso" && c.status !== "errore" && (
            <p className={c.suite_ok ? "text-success" : "text-destructive"}>
              {c.suite_ok ? "Test superati" : "Test non superati"}
            </p>
          )}
          {!!c.log.length && (
            <details>
              <summary>Cosa ha fatto l'agente</summary>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap text-xs">
                {c.log.slice(-30).join("\n")}
              </pre>
            </details>
          )}
          {!!c.files.length && (
            <Button
              size="sm"
              variant="ghost"
              className="self-start"
              onClick={() => setOpen(open === c.id ? null : c.id)}
            >
              {open === c.id ? "Nascondi differenze" : "Mostra differenze"}
            </Button>
          )}
          {open === c.id && detail.data?.diff && (
            <pre
              className="max-h-72 overflow-auto rounded bg-muted p-2 text-xs"
              data-testid="diff"
            >
              {detail.data.diff}
            </pre>
          )}
          <div className="flex gap-2">
            {c.status === "pronta" && (
              <Button
                size="sm"
                disabled={act.isPending}
                onClick={async () =>
                  (await confirm({
                    title: "Applicare la modifica?",
                    description:
                      "L'app si riavvierà; potrai annullarla in seguito.",
                    destructive: false,
                    confirmLabel: "Applica",
                  })) && act.mutate({ id: c.id, action: "apply" })
                }
              >
                Applica
              </Button>
            )}
            {["pronta", "test_rossi", "errore"].includes(c.status) && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => act.mutate({ id: c.id, action: "discard" })}
              >
                Scarta
              </Button>
            )}
            {c.status === "applicata" && (
              <Button
                size="sm"
                variant="outline"
                onClick={async () =>
                  (await confirm("Tornare alla versione precedente?")) &&
                  act.mutate({ id: c.id, action: "undo" })
                }
              >
                Annulla la modifica
              </Button>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
