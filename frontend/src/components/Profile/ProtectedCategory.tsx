import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ProfileDataService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const OPTIONS: [string, string][] = [
  ["", "Non indicato"],
  ["art1", "Art. 1 (disabilità)"],
  ["art18", "Art. 18 (orfani, vedove, profughi…)"],
]

/** Iscrizione L. 68/99: dato sensibile cifrato nella cassaforte, mai inviato all'AI. */
export default function ProtectedCategory({
  profileId,
}: {
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const key = profileKey(profileId, "protected")
  const current = useQuery({
    queryKey: key,
    queryFn: () =>
      ProfileDataService.dataGetProtected({
        path: { profile_id: profileId },
      }).then((r) => r.data),
    enabled: Boolean(profileId),
  })
  const save = useMutation({
    mutationFn: (value: string) =>
      ProfileDataService.dataPutProtected({
        path: { profile_id: profileId },
        body: { categoria: (value || null) as "art1" | "art18" | null },
      }),
    onSuccess: () => {
      showSuccessToast("Dato salvato in forma cifrata")
      queryClient.invalidateQueries({ queryKey: key })
    },
    onError: handleError.bind(showErrorToast),
  })
  const locked = current.data && !current.data.cassaforte_aperta
  return (
    <label className="flex flex-col gap-1 text-sm">
      Iscrizione alle categorie protette (L. 68/99)
      <select
        className="w-full max-w-72 rounded-md border px-2 py-1"
        aria-label="Iscrizione alle categorie protette"
        value={current.data?.categoria ?? ""}
        disabled={Boolean(locked) || save.isPending}
        onChange={(e) => save.mutate(e.target.value)}
      >
        {OPTIONS.map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      <span className="text-muted-foreground">
        {locked
          ? "Apri la cassaforte per vedere o cambiare questo dato."
          : "Resta cifrato sul computer: non va mai all'AI né nel CV. Serve l'iscrizione al collocamento mirato presso il Centro per l'impiego (con la DID)."}
      </span>
    </label>
  )
}
