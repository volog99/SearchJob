import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"

import { AppSettingsService, CompaniesService, type CompanyRow } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { preparedSummary } from "./companyText"
import { spontaneousTarget } from "./overview"

/** «Candidatura spontanea» nella scheda: la stessa preparazione di «Trova», per una sola azienda. */
export default function SpontaneousButton({
  row,
  profileId,
}: {
  row: CompanyRow
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  // stesse chiavi della pagina: nessuna richiesta in più
  const companies = useQuery({
    queryKey: [K.companies, profileId],
    queryFn: () =>
      CompaniesService.listCompanies({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const settings = useQuery({
    queryKey: [K.appSettings],
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  const target = spontaneousTarget(row, companies.data)
  const prepare = useMutation({
    mutationFn: (id: string) =>
      CompaniesService.prepareOutreach({
        path: { profile_id: profileId },
        body: {
          company_ids: [id],
          mode: settings.data?.spont_mode === "C" ? "C" : "B",
        },
      }),
    onSuccess: (r) => {
      const done = preparedSummary(r.data ?? [])
      if (done.kind === "success") showSuccessToast(done.text)
      else if (done.kind === "warning") toast.warning(done.text)
      else showErrorToast(done.text)
      queryClient.invalidateQueries({ queryKey: [K.outreach, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.companies, profileId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  if (!target) return null
  return (
    <div className="border-b px-4 py-3">
      <Button
        size="sm"
        disabled={prepare.isPending || !settings.data}
        onClick={() => prepare.mutate(target)}
      >
        {prepare.isPending ? "Preparo la lettera…" : "Candidatura spontanea"}
      </Button>
    </div>
  )
}
