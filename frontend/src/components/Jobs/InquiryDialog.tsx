// «Indaga su chi assume» (spec indagine §3 e §8): il pulsante nel dettaglio, con data e allarmi dell'indagine
// salvata, e la sua finestra. Nulla parte finché non si preme il pulsante.
import { Search } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import type { InquiryStartIn } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { errorText } from "@/lib/errorText"
import InquiryHead from "./Inquiry/InquiryHead"
import { EvidenceList, Judgement, Sections } from "./Inquiry/InquiryReport"
import InquirySources from "./Inquiry/InquirySources"
import { dayMonth } from "./Inquiry/inquiryText"
import useInquiry from "./Inquiry/useInquiry"

export default function InquiryButton({ jobId }: { jobId: string }) {
  const [open, setOpen] = useState(false)
  const [refresh, setRefresh] = useState(false) // chiesto con «Aggiorna», vale anche per la conferma
  const [deleting, setDeleting] = useState(false)
  const { query, data, start, remove, put } = useInquiry(jobId)
  const run = (body: InquiryStartIn) => {
    setRefresh(Boolean(body.refresh))
    start.mutate(body)
  }
  const alarms = data?.report?.allarmi?.length ?? 0
  const summary = data?.report && data.updated_at && (
    <span className={alarms ? "text-destructive" : "text-muted-foreground"}>
      {alarms
        ? `${alarms} ${alarms === 1 ? "allarme" : "allarmi"} · ${dayMonth(data.updated_at)}`
        : dayMonth(data.updated_at)}
    </span>
  )
  const failed = start.error ?? remove.error
  return (
    <>
      <Button
        variant="outline"
        className="self-start"
        onClick={() => {
          setOpen(true)
          setDeleting(false)
          // la prima volta il clic chiede subito (stima, o avvio se la conferma del costo è spenta)
          if (query.isSuccess && !data && !start.isPending)
            run({ include_person: false, refresh: false, confirmed: false })
        }}
      >
        <Search className="size-4" aria-hidden="true" />
        Indaga su chi assume
        {summary}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85vh] content-start overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>Indagine su chi assume</DialogTitle>
            <DialogDescription>
              Informazioni pubbliche trovate online, con le fonti. Restano sul
              tuo computer.
            </DialogDescription>
          </DialogHeader>
          <InquiryHead
            data={data}
            refresh={refresh}
            pending={start.isPending}
            onStart={run}
          />
          {(failed || query.isError) && (
            <p role="alert" className="text-sm text-destructive">
              {errorText(failed ?? query.error)}
            </p>
          )}
          {data?.report && (
            <>
              <Judgement report={data.report} evidence={data.evidence ?? []} />
              <Sections data={data} />
            </>
          )}
          {data && <InquirySources jobId={jobId} data={data} onPasted={put} />}
          <EvidenceList evidence={data?.evidence ?? []} />
          {query.data && (
            <div className="flex flex-wrap items-center gap-2 border-t pt-4">
              {deleting ? (
                <>
                  <span className="text-sm">
                    Si cancellano il giudizio e le prove.
                  </span>
                  <Button
                    variant="destructive"
                    size="sm"
                    disabled={remove.isPending}
                    onClick={() =>
                      remove.mutate(undefined, {
                        onSuccess: () => {
                          setOpen(false)
                          toast.success("Indagine eliminata")
                        },
                      })
                    }
                  >
                    Sì, elimina
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setDeleting(false)}
                  >
                    Annulla
                  </Button>
                </>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleting(true)}
                >
                  Elimina indagine
                </Button>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
