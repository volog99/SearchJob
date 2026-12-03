// Registro delle attività di ricerca del periodo, da esportare per il centro per l'impiego.
import { useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { ObligationsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { formatDate, romeDay } from "@/lib/dates"
import { runDownload, saveBlob } from "@/lib/download"
import { K } from "@/lib/queryKeys"

export default function ActivityJournal({ profileId }: { profileId: string }) {
  const [days, setDays] = useState(30)
  const [saved, setSaved] = useState(false) // spento: il PDF per il Centro per l'impiego resta essenziale
  const end = new Date()
  const start = new Date(end.getTime() - days * 86_400_000)
  const iso = romeDay
  const query = { start: iso(start), end: iso(end), saved_jobs: saved }
  const rows = useQuery({
    queryKey: [K.journal, profileId, days, saved],
    queryFn: () =>
      ObligationsService.getJournal({
        path: { profile_id: profileId },
        query,
      }).then(
        (r) =>
          r.data as {
            day: string
            kind: string
            who: string
            channel: string
            outcome: string
          }[],
      ),
  })
  const download = (fmt: "csv" | "pdf") =>
    runDownload(`registro:${fmt}`, async () => {
      const res = await ObligationsService.getJournal({
        path: { profile_id: profileId },
        query: { ...query, fmt },
        responseType: "blob",
      })
      saveBlob(res.data as unknown as Blob, `registro-attivita.${fmt}`)
    })
  return (
    <Card id="registro">
      <CardHeader>
        <CardTitle>Registro delle attività di ricerca</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-xs text-muted-foreground">
          Formato non ufficiale, da mostrare al Centro per l'impiego.
        </p>
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="registro-periodo">Periodo</Label>
            <select
              id="registro-periodo"
              className="h-9 rounded-md border bg-background px-2"
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              <option value={30}>Ultimo mese</option>
              <option value={90}>Ultimi 3 mesi</option>
              <option value={365}>Ultimo anno</option>
            </select>
          </div>
          <div className="flex h-9 items-center gap-2">
            <Switch
              id="registro-salvati"
              checked={saved}
              onCheckedChange={setSaved}
            />
            <Label htmlFor="registro-salvati">
              Mostra anche gli annunci salvati
            </Label>
          </div>
          <Button variant="outline" onClick={() => download("pdf")}>
            Scarica PDF
          </Button>
          <Button variant="outline" onClick={() => download("csv")}>
            Scarica CSV
          </Button>
        </div>
        <ul className="flex flex-col text-sm">
          {(rows.data ?? []).map((r, i) => (
            <li
              key={`${r.day}-${i}`}
              className="flex flex-wrap gap-3 border-b py-2"
            >
              <span className="w-24 text-muted-foreground">
                {formatDate(r.day)}
              </span>
              <span className="w-32 font-medium">{r.kind}</span>
              <span className="flex-1">{r.who}</span>
              <span className="text-muted-foreground">{r.outcome}</span>
            </li>
          ))}
          {rows.data?.length === 0 && (
            <li className="text-muted-foreground">
              Nessuna attività nel periodo.
            </li>
          )}
        </ul>
      </CardContent>
    </Card>
  )
}
