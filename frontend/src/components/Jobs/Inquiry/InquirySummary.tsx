// Sul pulsante: «Aspetta te», oppure allarmi confermati (rosso), segnalazioni isolate (grigio) e data.
import type { InquiryOut } from "@/client"
import { dayMonth } from "./inquiryText"

export default function InquirySummary({
  data,
  waiting,
}: {
  data: InquiryOut | null
  waiting: boolean
}) {
  if (waiting)
    return <span className="font-medium text-warning">Aspetta te</span>
  if (!data?.report || !data.updated_at) return null
  const all = data.report.allarmi ?? []
  const isolated = all.filter((a) => a.isolata).length
  const sure = all.length - isolated
  const day = dayMonth(data.updated_at)
  return (
    <span className="text-muted-foreground">
      {sure > 0 && (
        <>
          <span className="text-destructive">
            {sure} {sure === 1 ? "allarme" : "allarmi"}
          </span>
          {" · "}
        </>
      )}
      {isolated > 0 &&
        `${isolated} ${isolated === 1 ? "isolata" : "isolate"} · `}
      {day}
    </span>
  )
}
