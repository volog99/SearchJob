import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { FindingsService } from "@/client"
import { Button } from "@/components/ui/button"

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
    queryKey: ["profile", profileId, "findings"],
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
        queryKey: ["profile", profileId, "findings"],
      }),
  })
  if (!data?.length) return null
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-amber-50 p-3 dark:bg-amber-950/30">
      <div className="text-sm font-semibold text-amber-800 dark:text-amber-300">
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
