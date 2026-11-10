import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Upload } from "lucide-react"
import { useRef, useState } from "react"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export default function DropZone({ profileId }: { profileId: string }) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [sending, setSending] = useState<{
    name: string
    index: number
    total: number
    percent: number
  } | null>(null)
  const upload = useMutation({
    // un file per richiesta: così si vede l'avanzamento in byte di ognuno
    mutationFn: async (files: File[]) => {
      for (const [index, file] of files.entries()) {
        setSending({ name: file.name, index, total: files.length, percent: 0 })
        await DocumentsService.uploadDocuments({
          path: { profile_id: profileId },
          body: { files: [file] },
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
        await queryClient.invalidateQueries({
          queryKey: ["profile", profileId],
        })
      }
      return files.length
    },
    onSuccess: (count) =>
      showSuccessToast(
        `${count} documenti caricati: segui l'analisi nell'archivio`,
      ),
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      setSending(null)
      queryClient.invalidateQueries({ queryKey: ["profile", profileId] })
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
      className={`flex flex-wrap items-center gap-4 rounded-xl border-2 border-dashed p-5 ${over ? "border-primary bg-primary/5" : "border-primary/40 bg-primary/5"}`}
    >
      <Upload className="size-7 text-primary" aria-hidden="true" />
      <div className="min-w-60 flex-1">
        <div className="font-semibold">Trascina qui i tuoi documenti</div>
        <div className="text-sm text-muted-foreground">
          CV, percorso lavoratore, attestati, carta d'identità e patente (fronte
          e retro)… In qualsiasi formato: PDF, foto del telefono (anche HEIC),
          Word, OpenOffice, RTF, pagine web, email con allegati e archivi ZIP.
          Il software li legge, li rinomina, li archivia e aggiorna il profilo.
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
        onClick={() => input.current?.click()}
        disabled={upload.isPending}
      >
        Scegli file
      </Button>
    </section>
  )
}
