// Una proposta di fonte: cosa è in chiaro, «Attiva»/«Impara» (con il costo), recensioni, «Scarta».

import { useMutation } from "@tanstack/react-query"
import { type Source, SourcesService } from "@/client"
import { costOf } from "@/components/Common/AiCost"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import ReviewsDialog from "./ReviewsDialog"
import { ACTIVATE_LABEL, CLASS_LABEL, KIND_LABEL } from "./sourceLabels"

type Kind =
  | "api_ufficiale"
  | "endpoint_pubblico"
  | "jsonld_ats"
  | "layout"
  | "solo_email"

export default function ProposalRow({
  source,
  profileId,
  onDone,
}: {
  source: Source
  profileId: string
  onDone: () => void
}) {
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const cfg = (source.config ?? {}) as Record<string, unknown>
  const classe = typeof cfg.classe === "string" ? cfg.classe : ""
  const domain = typeof cfg.domain === "string" ? cfg.domain : ""
  const activate = useMutation({
    mutationFn: async (confirmed: boolean): Promise<void> => {
      if (source.kind !== "sito") {
        await SourcesService.setSourceStatus({
          path: { source_id: source.id ?? "" },
          body: { status: "attiva" },
        })
        return
      }
      const [done] = (
        await SourcesService.activateSelected({
          path: { profile_id: profileId },
          body: { items: [{ domain, kind: classe as Kind }], confirmed },
        })
      ).data
      if (done?.status === "conferma_costo") {
        const ok = await confirm({
          title: "Imparare questo sito con l'AI?",
          description: `Si fa una volta sola. Costo stimato: ${(await costOf("cacciatore")) ?? `circa ${done.estimate} token`}.`,
          confirmLabel: "Impara",
          destructive: false,
        })
        if (ok) return activate.mutateAsync(true)
        return
      }
      if (done?.status === "non_leggibile")
        throw new Error(
          done.reason || "Il sito non si riesce a leggere in automatico",
        )
      if (done?.status === "proposta" && done.source_id) {
        // sito imparato: prima si guarda l'anteprima, poi si decide se usarlo
        const titles = (done.preview ?? [])
          .map((p) => (p as { title?: string }).title)
          .filter(Boolean)
          .slice(0, 3)
          .join(" · ")
        const use = await confirm({
          title: `Ho letto ${done.preview?.length ?? 0} annunci di prova: usare questo sito?`,
          description:
            titles || "Nessun titolo letto: controlla il sito prima di usarlo.",
          confirmLabel: "Usa questo sito",
          destructive: false,
        })
        if (!use) return // resta tra le proposte
        await SourcesService.setSourceStatus({
          path: { source_id: done.source_id },
          body: { status: "attiva" },
        })
        showSuccessToast("Sito aggiunto alle fonti attive")
      }
      if (done?.guide) showSuccessToast(done.guide)
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: onDone,
  })
  const discard = useMutation({
    mutationFn: () =>
      SourcesService.deleteSource({ path: { source_id: source.id ?? "" } }),
    onSettled: onDone,
  })
  const what = CLASS_LABEL[classe] ?? KIND_LABEL[source.kind] ?? "Sito trovato"
  return (
    <li className="flex flex-wrap items-center gap-3 border-t py-3 text-sm">
      <span className="min-w-60 flex-1">
        <b>{source.name || domain}</b>
        <br />
        <span className="text-muted-foreground">
          {what}
          {typeof cfg.pertinenza === "number" &&
            ` · pertinenza ${cfg.pertinenza}/100`}
          <Technical> · {classe || source.kind}</Technical>
        </span>
      </span>
      {domain && <ReviewsDialog domain={domain} />}
      <Button
        size="sm"
        disabled={activate.isPending}
        onClick={() => activate.mutate(false)}
        aria-label={`${ACTIVATE_LABEL[classe] ?? "Attiva"} ${source.name || domain}`}
      >
        {ACTIVATE_LABEL[classe] ?? "Attiva"}
      </Button>
      <Button
        size="sm"
        variant="outline"
        disabled={discard.isPending}
        onClick={() => discard.mutate()}
      >
        Scarta
      </Button>
    </li>
  )
}
