// Versioni generate del CV (R6, F43): Scarica, Duplica ed Elimina, ciascuna con i propri file.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { CvService, type GeneratedCV } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { downloadDocument } from "@/lib/download"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { STYLES } from "./sheet"

const label = (cv: GeneratedCV) =>
  `CV ${STYLES.find((s) => s.id === cv.style)?.label ?? cv.style} v${cv.version}`

export default function CvVersions({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const key = profileKey(profileId, "cv-versions")
  const list = useQuery({
    queryKey: key,
    queryFn: () =>
      CvService.listCv({ path: { profile_id: profileId } }).then((r) => r.data),
  })
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: profileKey(profileId) })
  const duplicate = useMutation({
    mutationFn: (cv: GeneratedCV) =>
      CvService.duplicate({
        path: { profile_id: profileId, cv_id: cv.id ?? "" },
      }),
    onSuccess: () => {
      showSuccessToast("Versione duplicata")
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const remove = useMutation({
    mutationFn: (cv: GeneratedCV) =>
      CvService.removeVersion({
        path: { profile_id: profileId, cv_id: cv.id ?? "" },
      }),
    onSuccess: () => {
      showSuccessToast("Versione eliminata, con i suoi file")
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const askRemove = async (cv: GeneratedCV) => {
    const ok = await confirm({
      title: `Eliminare ${label(cv)}?`,
      description: "Si cancellano anche il PDF e il DOCX di questa versione.",
      confirmLabel: "Elimina",
      destructive: true,
    })
    if (ok) remove.mutate(cv)
  }
  const rows = list.data ?? []
  return (
    <section aria-label="Versioni del CV" className="flex flex-col gap-2">
      {list.isError && (
        <p className="text-sm text-warning">
          Non riesco a leggere le versioni: riprova.
        </p>
      )}
      {!list.isLoading && rows.length === 0 && (
        <p className="text-sm text-muted-foreground">
          Nessuna versione: premi «Genera PDF e DOCX» per crearne una.
        </p>
      )}
      <ul className="flex flex-col gap-1" data-testid="versioni-cv">
        {rows.map((cv) => (
          <li
            key={cv.id}
            className="flex flex-wrap items-center gap-2 rounded-md border p-2 text-sm"
          >
            <span className="min-w-0 flex-1">
              <b>{label(cv)}</b>
              <span className="block text-muted-foreground">
                {cv.purpose === "generale" ? "dal profilo" : "su misura"} ·{" "}
                {cv.lang === "en" ? "inglese" : "italiano"} ·{" "}
                {cv.created_at ? formatDate(cv.created_at) : ""}
              </span>
            </span>
            {cv.pdf_document_id && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  downloadDocument(cv.pdf_document_id ?? "", `${label(cv)}.pdf`)
                }
              >
                PDF
              </Button>
            )}
            {cv.docx_document_id && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  downloadDocument(
                    cv.docx_document_id ?? "",
                    `${label(cv)}.docx`,
                  )
                }
              >
                DOCX
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              disabled={duplicate.isPending}
              aria-label={`Duplica ${label(cv)}`}
              onClick={() => duplicate.mutate(cv)}
            >
              Duplica
            </Button>
            <Button
              variant="ghost"
              size="sm"
              disabled={remove.isPending}
              aria-label={`Elimina ${label(cv)}`}
              onClick={() => askRemove(cv)}
            >
              Elimina
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}
