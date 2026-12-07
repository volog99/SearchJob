// Linguetta «Fonti» di Annunci: Cerca, Dal tuo elenco, tabella Fonti e, solo se ce ne sono, i siti da imparare.

import { useQuery, useQueryClient } from "@tanstack/react-query"
import { SourcesService } from "@/client"
import Box from "@/components/Box/Box"
import EmptyState from "@/components/Common/EmptyState"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import FindSources from "./FindSources"
import LearnedForms from "./LearnedForms"
import ProposalRow from "./ProposalRow"
import SourcesTable, { SourcesSkeleton } from "./SourcesTable"
import { tableSummary } from "./sourceRows"
import UserSitesCard from "./UserSitesCard"

export function useSources(profileId: string) {
  return useQuery({
    queryKey: [K.sources, profileId],
    queryFn: () =>
      SourcesService.listSources({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
    meta: { errorToast: false }, // l'errore si vede nel riquadro, con «Riprova»
  })
}

export function SourcesBoxes({
  profileId,
  sources,
  onDone,
}: {
  profileId: string
  sources: Pick<
    ReturnType<typeof useSources>,
    "data" | "isPending" | "isError" | "error" | "refetch"
  >
  onDone: () => void
}) {
  const all = sources.data ?? []
  const proposals = all.filter((s) => s.status === "proposta")
  const rows = all.filter((s) => s.status !== "proposta")
  return (
    <>
      <Box
        title="Fonti"
        id="fonti-elenco"
        actions={
          rows.length > 0 && (
            <span
              className="text-[13px] text-muted-foreground"
              data-testid="fonti-riepilogo"
            >
              {tableSummary(all)}
            </span>
          )
        }
      >
        {sources.isPending ? (
          <SourcesSkeleton />
        ) : sources.isError ? (
          <EmptyState
            title="Non riesco a leggere le fonti."
            description={errorText(sources.error)}
            action={<Button onClick={() => sources.refetch()}>Riprova</Button>}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            title="Nessuna fonte configurata."
            description="Cerca nuove fonti qui sopra o aggiungine una a mano."
          />
        ) : (
          <SourcesTable profileId={profileId} sources={all} />
        )}
      </Box>
      {proposals.length > 0 && (
        <Box title="Siti da imparare" id="fonti-proposte">
          <ul className="flex flex-col px-4" data-testid="proposte-fonti">
            {proposals.map((s) => (
              <ProposalRow
                key={s.id}
                source={s}
                profileId={profileId}
                onDone={onDone}
              />
            ))}
          </ul>
        </Box>
      )}
    </>
  )
}

export default function SourcesTab({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const sources = useSources(profileId)
  return (
    <div className="flex flex-col gap-5" data-testid="scheda-fonti">
      <FindSources key={profileId} profileId={profileId} />
      <UserSitesCard profileId={profileId} />
      <SourcesBoxes
        profileId={profileId}
        sources={sources}
        onDone={() =>
          queryClient.invalidateQueries({ queryKey: [K.sources, profileId] })
        }
      />
      <LearnedForms />
    </div>
  )
}
