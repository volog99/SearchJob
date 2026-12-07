// Una proposta di fonte: cosa è in chiaro, «Attiva»/«Impara» (con il costo), recensioni, «Scarta».

import { useMutation } from "@tanstack/react-query"
import { useState } from "react"
import { type Source, SourcesService } from "@/client"
import Technical from "@/components/Common/Technical"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import LearnDialog from "./Learn/LearnDialog"
import { rowSummary } from "./Learn/learnState"
import {
  learningBySource,
  useProfileLearning,
} from "./Learn/useProfileLearning"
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
  const [learnOpen, setLearnOpen] = useState(false)
  const learn = learningBySource(useProfileLearning(profileId).data).get(
    source.id ?? "",
  )
  const summary = learn ? rowSummary(learn) : null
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
  const learnable = source.kind === "sito" && classe === "layout"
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
      {summary && (
        <Badge tone={summary.tone} data-testid="stato-riga-apprendimento">
          {summary.label}
        </Badge>
      )}
      <Button
        size="sm"
        disabled={activate.isPending}
        onClick={() =>
          learnable ? setLearnOpen(true) : activate.mutate(false)
        }
        aria-label={`${summary?.button ?? ACTIVATE_LABEL[classe] ?? "Attiva"} ${source.name || domain}`}
      >
        {summary?.button ?? ACTIVATE_LABEL[classe] ?? "Attiva"}
      </Button>
      <Button
        size="sm"
        variant="outline"
        disabled={discard.isPending}
        onClick={() => discard.mutate()}
      >
        Scarta
      </Button>
      {learnOpen && (
        <LearnDialog
          open
          target={{
            id: source.id ?? "",
            name: source.name || domain,
            url: typeof cfg.url === "string" ? cfg.url : domain,
          }}
          onOpenChange={(o) => {
            if (!o) {
              setLearnOpen(false)
              onDone()
            }
          }}
        />
      )}
    </li>
  )
}
