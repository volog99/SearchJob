// «Indaga»: l'Assistente spiega perché l'azione non è riuscita e propone la soluzione (con fonti dal web se serve).
import { useMutation } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { ExternalLink } from "lucide-react"

import { type ActionLog, ActionsService } from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

const ACTIONS: Record<string, { label: string; to?: string }> = {
  apri_collegamenti: {
    label: "Apri i collegamenti",
    to: "/settings/connettori",
  },
  apri_email: {
    label: "Apri le impostazioni email",
    to: "/settings/candidature",
  },
  sblocca_cassaforte: {
    label: "Sblocca la cassaforte",
    to: "/settings/sicurezza",
  },
  apri_chiavi: { label: "Apri le chiavi API", to: "/settings/sistema" },
  apri_fonti: { label: "Apri le fonti", to: "/annunci" },
  riprova: { label: "Chiudi e riprova" },
}

export default function InvestigateDialog({
  row,
  onClose,
}: {
  row: ActionLog
  onClose: () => void
}) {
  const navigate = useNavigate()
  const cost = useAiCost("indagatore")
  const run = useMutation({
    mutationFn: () =>
      ActionsService.investigate({ path: { log_id: row.id ?? "" } }).then(
        (r) => r.data,
      ),
  })
  const out = run.data ?? (row.investigation as typeof run.data | null) ?? null
  const action = out?.azione ? ACTIONS[out.azione] : undefined
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg" data-testid="indagine">
        <DialogHeader>
          <DialogTitle>Indagine: {row.action}</DialogTitle>
          <DialogDescription>
            {row.message ?? "L'azione non ha dato il risultato atteso."}
          </DialogDescription>
        </DialogHeader>
        {!out && (
          <div className="flex flex-col gap-2 text-sm">
            <p>
              L'Assistente legge cosa è successo (senza i tuoi dati personali)
              e, se il problema è di un servizio esterno, cerca la soluzione sul
              web.
            </p>
            <Button onClick={() => run.mutate()} disabled={run.isPending}>
              {run.isPending ? "Indago…" : `Indaga (${cost || "usa l'AI"})`}
            </Button>
            {run.isError && (
              <p className="text-destructive">{errorReason(run.error)}</p>
            )}
          </div>
        )}
        {out && (
          <div className="flex flex-col gap-3 text-sm">
            <p>
              <b>Perché è successo:</b> {out.causa}
            </p>
            <div>
              <b>Cosa fare:</b>
              <p className="whitespace-pre-line">{out.soluzione}</p>
            </div>
            {(out.fonti ?? []).length > 0 && (
              <ul className="flex flex-col gap-1">
                {(out.fonti ?? []).map((f) => (
                  <li key={String(f.url)}>
                    <a
                      href={String(f.url)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 underline"
                    >
                      {String(f.titolo)}
                      <ExternalLink className="size-3" aria-hidden />
                    </a>
                  </li>
                ))}
              </ul>
            )}
            {action && (
              <Button
                onClick={() => {
                  onClose()
                  if (action.to) navigate({ to: action.to })
                }}
              >
                {action.label}
              </Button>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
