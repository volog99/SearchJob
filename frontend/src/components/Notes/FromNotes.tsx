import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { NotesService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"

export const OPEN_NOTES = "searchjob:open-notes"

/** Riquadro «Dagli appunti» nelle schede collegate (annuncio, candidatura, contatto). */
export default function FromNotes({
  kind,
  targetId,
}: {
  kind: "job" | "application" | "contact"
  targetId: string
}) {
  const { active } = useActiveProfile()
  const profileId = active?.id ?? ""
  const queryClient = useQueryClient()
  const links = useQuery({
    queryKey: [K.noteLinks, profileId, kind, targetId],
    queryFn: () =>
      NotesService.readLinks({
        path: { profile_id: profileId },
        query: { kind, target_id: targetId },
      }).then((r) => r.data),
    enabled: Boolean(profileId && targetId),
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      NotesService.deleteLink({ path: { link_id: id } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [K.noteLinks] }),
  })
  if (!links.data?.length) return null
  return (
    <section className="flex flex-col gap-2 rounded-md border p-3 text-sm">
      <h3 className="font-semibold">Dagli appunti</h3>
      {links.data.map((l) => (
        <div key={l.id} className="flex flex-col gap-1">
          <p className="whitespace-pre-wrap">{l.snippet}</p>
          <div className="flex flex-wrap items-center gap-2">
            {l.status === "modificato" && (
              <Badge variant="outline">modificato negli appunti</Badge>
            )}
            {l.status === "rimosso" && (
              <Badge variant="outline">rimosso dagli appunti</Badge>
            )}
            <Button
              size="sm"
              variant="link"
              className="h-auto p-0"
              onClick={() => window.dispatchEvent(new CustomEvent(OPEN_NOTES))}
            >
              Apri negli appunti
            </Button>
            {l.status !== "ok" && (
              <Button
                disabled={remove.isPending}
                size="sm"
                variant="ghost"
                className="h-auto p-0 text-destructive"
                onClick={() => remove.mutate(l.id)}
              >
                Elimina collegamento
              </Button>
            )}
          </div>
        </div>
      ))}
    </section>
  )
}
