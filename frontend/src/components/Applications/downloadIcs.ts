// «Aggiungi al calendario»: il file .ics del colloquio, scaricato dal server (data e luogo salvati nella candidatura).
import { type ApplicationOut, ApplicationsService } from "@/client"
import { runDownload, saveBlob } from "@/lib/download"

export const downloadIcs = (app: Pick<ApplicationOut, "id" | "company">) =>
  runDownload(`ics:${app.id}`, async () => {
    const res = await ApplicationsService.interviewCalendar({
      path: { application_id: app.id },
      responseType: "blob",
    })
    saveBlob(res.data, `Colloquio_${app.company ?? "azienda"}.ics`)
  })
