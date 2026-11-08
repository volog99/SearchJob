import { useQuery } from "@tanstack/react-query"
import { Download, FileText } from "lucide-react"
import { useState } from "react"

import { DocumentsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"

const CATEGORY: Record<string, string> = {
  identita: "Identità",
  lavoro: "Lavoro",
  formazione: "Formazione",
  cv_generati: "CV generati",
  altro: "Altro",
}

async function download(id: string, name: string) {
  const res = await DocumentsService.download({
    path: { document_id: id },
    responseType: "blob",
  })
  const url = URL.createObjectURL(res.data as unknown as Blob)
  const a = document.createElement("a")
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

export default function Archive({ profileId }: { profileId: string }) {
  const [q, setQ] = useState("")
  const { data } = useQuery({
    queryKey: ["profile", profileId, "archive", q],
    queryFn: () =>
      DocumentsService.archive({
        path: { profile_id: profileId },
        query: { q: q || null },
      }).then((r) => r.data),
    refetchInterval: 5000,
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>Archivio documenti</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Input
          aria-label="Cerca documento"
          placeholder="Cerca documento…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        {(data ?? []).map((group) => (
          <div key={group.category}>
            <h3 className="mb-1 text-xs font-semibold uppercase text-muted-foreground">
              {CATEGORY[group.category] ?? group.category}
            </h3>
            {group.documents.map((d) => (
              <div
                key={d.id}
                className="flex min-h-11 items-center gap-2 border-t text-sm"
              >
                <FileText
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <span className="flex-1 truncate">
                  {d.archive_name ?? d.original_name}
                </span>
                {d.status !== "analizzato" && (
                  <Badge variant="outline">{d.status.replace("_", " ")}</Badge>
                )}
                {(group.warnings[d.id] ?? []).map((w) => (
                  <Badge key={w} variant="destructive">
                    {w}
                  </Badge>
                ))}
                <button
                  type="button"
                  aria-label={`Scarica ${d.archive_name ?? d.original_name}`}
                  className="rounded p-2 hover:bg-muted"
                  onClick={() =>
                    download(d.id, d.archive_name ?? d.original_name)
                  }
                >
                  <Download className="size-4" />
                </button>
              </div>
            ))}
          </div>
        ))}
        {data?.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nessun documento caricato.
          </p>
        )}
      </CardContent>
    </Card>
  )
}
