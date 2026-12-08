// «Indaga su chi assume» (spec indagine §3 e §8): il pulsante nel dettaglio, con data e allarmi dell'indagine
// salvata, e la sua finestra. Nulla parte finché non si preme il pulsante.
import { Search } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Ring } from "@/components/ui/progress"
import { errorText } from "@/lib/errorText"
import InquiryDelete from "./Inquiry/InquiryDelete"
import InquiryHead from "./Inquiry/InquiryHead"
import {
  Alarms,
  EvidenceList,
  Judgement,
  Sections,
} from "./Inquiry/InquiryReport"
import InquirySources from "./Inquiry/InquirySources"
import InquirySummary from "./Inquiry/InquirySummary"
import { siteName } from "./Inquiry/inquiryText"
import useInquiry from "./Inquiry/useInquiry"

export default function InquiryButton({ jobId }: { jobId: string }) {
  const [open, setOpen] = useState(false)
  const wanted = useRef(false) // il clic ha chiesto un'indagine: parte appena si sa che non c'è
  const { query, data, start, remove, put } = useInquiry(jobId)
  const waiting =
    data?.status === "in_corso"
      ? (data.sources ?? []).find((s) => s.status === "attesa_capo")?.site
      : undefined

  // la prima volta il clic chiede subito (stima, o avvio se la conferma del costo è spenta)
  const { mutate } = start
  useEffect(() => {
    if (!open || !query.isSuccess || !wanted.current) return
    wanted.current = false
    if (!data)
      mutate({ include_person: false, refresh: false, confirmed: false })
  }, [open, query.isSuccess, data, mutate])

  // a finestra chiusa il controllo da risolvere si annuncia: scade in 3 minuti
  const openRef = useRef(open)
  openRef.current = open
  useEffect(() => {
    if (waiting && !openRef.current)
      toast.warning(
        `${siteName(waiting)} chiede un controllo: risolvilo entro 3 minuti nella finestra del browser.`,
        { id: `indagine-${jobId}`, duration: 15000 },
      )
  }, [waiting, jobId])

  const failed = start.error ?? remove.error
  return (
    <>
      <Button
        variant="outline"
        className="h-auto min-h-9 flex-wrap self-start"
        onClick={() => {
          wanted.current = true
          setOpen(true)
        }}
      >
        <Search className="size-4" aria-hidden="true" />
        Indaga su chi assume
        <InquirySummary data={data} waiting={Boolean(waiting)} />
      </Button>
      <Dialog
        open={open}
        onOpenChange={(next) => {
          if (!next) wanted.current = false
          setOpen(next)
        }}
      >
        <DialogContent className="max-h-[85vh] content-start overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>Indagine su chi assume</DialogTitle>
            <DialogDescription>
              Informazioni pubbliche trovate online, con le fonti. Restano sul
              tuo computer.
            </DialogDescription>
          </DialogHeader>
          {query.isPending ? (
            <p className="flex items-center gap-2 text-sm">
              <Ring aria-label="Carico" /> Carico…
            </p>
          ) : (
            <InquiryHead
              data={data}
              pending={start.isPending}
              onStart={mutate}
            />
          )}
          {(failed || query.isError) && (
            <p role="alert" className="text-sm text-destructive">
              {errorText(failed ?? query.error)}
            </p>
          )}
          {data?.report && (
            <>
              <Alarms report={data.report} evidence={data.evidence ?? []} />
              <Judgement report={data.report} evidence={data.evidence ?? []} />
              <Sections data={data} />
            </>
          )}
          {data && <InquirySources jobId={jobId} data={data} onPasted={put} />}
          <EvidenceList
            evidence={data?.evidence ?? []}
            open={Boolean(data?.report && !data.report.giudizio?.length)}
          />
          {query.data && query.data.saved !== false && (
            <InquiryDelete remove={remove} onDeleted={() => setOpen(false)} />
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
