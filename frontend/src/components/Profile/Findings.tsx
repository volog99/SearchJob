import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { FindingsService } from "@/client"
import { Button } from "@/components/ui/button"
import { profileKey } from "@/lib/queryKeys"

const KIND: Record<string, string> = {
  incongruenza: "Incongruenza",
  buco: "Buco di carriera",
  mancante_nel_cv: "Manca nel CV",
  scadenza: "Scadenza",
  forma: "Forma",
}

export default function Findings({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: profileKey(profileId, "findings"),
    queryFn: () =>
      FindingsService.listFindings({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const setStatus = useMutation({
    mutationFn: ({
      id,
      status,
    }: {
      id: string
      status: "risolta" | "ignorata"
    }) =>
      FindingsService.setStatus({ path: { finding_id: id }, body: { status } }),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "findings"),
      }),
  })
  if (!data?.length) return null
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-warning-soft p-3/30">
      <div className="text-sm font-semibold text-warning">
        Da controllare ({data.length})
      </div>
      {data.map((f) => (
        <div
          key={f.id}
          className="flex flex-wrap items-center justify-between gap-2 text-sm"
        >
          <span>
            <b>{KIND[f.kind] ?? f.kind}:</b> {f.message}
          </span>
          <span className="flex gap-1">
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                setStatus.mutate({ id: f.id ?? "", status: "risolta" })
              }
            >
              Fatto
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() =>
                setStatus.mutate({ id: f.id ?? "", status: "ignorata" })
              }
            >
              Ignora
            </Button>
          </span>
        </div>
      ))}
    </div>
  )
}
