// «Elimina indagine», in due passi.
import type { UseMutationResult } from "@tanstack/react-query"
import { useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Ring } from "@/components/ui/progress"

export default function InquiryDelete({
  remove,
  onDeleted,
}: {
  remove: UseMutationResult<unknown, Error, void>
  onDeleted: () => void
}) {
  const [asking, setAsking] = useState(false)
  return (
    <div className="flex flex-wrap items-center gap-2 border-t pt-4">
      {asking ? (
        <>
          <span className="text-sm">Si cancellano il giudizio e le prove.</span>
          <Button
            variant="destructive"
            size="sm"
            disabled={remove.isPending}
            onClick={() =>
              remove.mutate(undefined, {
                onSuccess: () => {
                  onDeleted()
                  toast.success("Indagine eliminata")
                },
              })
            }
          >
            {remove.isPending && <Ring aria-label="Elimino" />}
            {remove.isPending ? "Elimino…" : "Sì, elimina"}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setAsking(false)}>
            Annulla
          </Button>
        </>
      ) : (
        <Button variant="ghost" size="sm" onClick={() => setAsking(true)}>
          Elimina indagine
        </Button>
      )}
    </div>
  )
}
