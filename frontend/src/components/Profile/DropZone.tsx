import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Upload } from "lucide-react"
import { useRef, useState } from "react"

import { DocumentsService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export default function DropZone({ profileId }: { profileId: string }) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const upload = useMutation({
    mutationFn: (files: File[]) =>
      DocumentsService.uploadDocuments({
        path: { profile_id: profileId },
        body: { files },
      }),
    onSuccess: (res) =>
      showSuccessToast(
        `${res.data.length} documenti caricati: analisi in corso`,
      ),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["profile", profileId] }),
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
          e retro)… Il software li legge, li rinomina, li archivia e aggiorna il
          profilo.
        </div>
      </div>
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
