import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Upload } from "lucide-react"
import { useRef, useState } from "react"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { refreshProfile } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import UploadSummaryDialog from "./UploadSummaryDialog"
import { uploadedMessage } from "./uploadText"

const IMAGE = /\.(jpe?g|png|heic|heif|webp|tiff?|bmp|gif)$/i

/** Le foto vanno unite in un PDF solo se sono almeno due e sono tutte immagini. */
export const canMerge = (names: string[]) =>
  names.length > 1 && names.every((n) => IMAGE.test(n))

export default function DropZone({
  profileId,
  summary = true,
  firstRun = false,
}: {
  profileId: string
  /** `false`: niente finestra «Dati trovati» a fine caricamento (primo avvio: l'AI non c'è ancora). */
  summary?: boolean
  /** Primo avvio: testo del solo CV, letto sul PC (al cloud solo con la tua conferma), niente avvisi a tempo. */
  firstRun?: boolean
}) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [merge, setMerge] = useState(false)
  const [shown, setShown] = useState<{ batch: string; known: string[] } | null>(
    null,
  )
  const [sending, setSending] = useState<{
    name: string
    index: number
    total: number
    percent: number
  } | null>(null)
  const upload = useMutation({
    // un file per richiesta: così si vede l'avanzamento in byte di ognuno
    mutationFn: async (files: File[]) => {
      const batch = crypto.randomUUID()
      const known: string[] = []
      const together = merge && canMerge(files.map((f) => f.name))
      const groups = together ? [files] : files.map((f) => [f])
      for (const [index, group] of groups.entries()) {
        const file = group[0]
        setSending({ name: file.name, index, total: groups.length, percent: 0 })
        const { data } = await DocumentsService.uploadDocuments({
          path: { profile_id: profileId },
          query: { batch, merge_images: together },
          body: { files: group },
          onUploadProgress: (e) =>
            setSending(
              (s) =>
                s && {
                  ...s,
                  percent: Math.round(
                    (100 * e.loaded) / (e.total || file.size || 1),
                  ),
                },
            ),
        })
        for (const doc of data ?? [])
          if (doc.upload_batch !== batch) known.push(doc.original_name)
        await refreshProfile(queryClient, profileId)
      }
      if (summary) setShown({ batch, known })
      return groups.length
    },
    // nel primo avvio la pagina stessa dice «Leggo il documento…»: niente avviso che resti sullo schermo tra i passi
    onSuccess: (count) => {
      if (!firstRun) showSuccessToast(uploadedMessage(count, summary))
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      setSending(null)
      refreshProfile(queryClient, profileId)
    },
  })
  const send = (list: FileList | null) =>
    list?.length && upload.mutate(Array.from(list))

  return (
    <section
      aria-label="Carica documenti"
      onDragOver={(e) => {
        e.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault()
        setOver(false)
        send(e.dataTransfer.files)
      }}
      className={`flex flex-wrap items-center gap-4 rounded-[10px] border border-dashed p-5 transition-colors duration-150 ${over ? "border-primary bg-primary-soft" : "border-border-strong bg-surface-2"}`}
    >
      <Upload className="size-7 text-primary" aria-hidden="true" />
      <div className="min-w-60 flex-1">
        <div className="font-semibold">
          {firstRun ? "Trascina qui il CV" : "Trascina qui i tuoi documenti"}
        </div>
        <div className="text-sm text-muted-foreground">
          {firstRun
            ? "PDF, Word o foto. Lo leggo sul PC; al cloud solo se me lo confermi, ogni volta."
            : "CV, percorso lavoratore, attestati, carta d'identità e patente (fronte e retro)… In qualsiasi formato: PDF, foto del telefono (anche HEIC), Word, OpenOffice, RTF, pagine web, email con allegati e archivi ZIP. Il software li legge, li rinomina, li archivia e aggiorna il profilo."}
        </div>
      </div>
      {sending && (
        <div className="flex w-full flex-col gap-1" data-testid="invio-file">
          <span className="text-sm">
            Invio {sending.index + 1} di {sending.total}: {sending.name} —{" "}
            {sending.percent}%
          </span>
          <Progress value={sending.percent} aria-label="Invio del file" />
        </div>
      )}
      <input
        ref={input}
        type="file"
        multiple
        hidden
        onChange={(e) => send(e.target.files)}
        data-testid="file-input"
      />
      <Button
        variant="outline"
        onClick={() => input.current?.click()}
        disabled={upload.isPending}
      >
        Scegli file
      </Button>
      <div className="flex w-full items-center gap-2 text-sm">
        <Switch id="unisci-foto" checked={merge} onCheckedChange={setMerge} />
        <Label htmlFor="unisci-foto" className="font-normal">
          {firstRun
            ? "Più foto del CV: uniscile in un solo PDF (una pagina per foto)"
            : "Più foto dello stesso documento: uniscile in un solo PDF (una pagina per foto)"}
        </Label>
      </div>
      {shown && (
        <UploadSummaryDialog
          key={shown.batch}
          profileId={profileId}
          batch={shown.batch}
          known={shown.known}
          onClose={() => setShown(null)}
        />
      )}
    </section>
  )
}
