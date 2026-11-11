import { useQuery } from "@tanstack/react-query"

import { SourcesService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { K } from "@/lib/queryKeys"

const TONE: Record<string, string> = {
  positivo: "positivo",
  neutro: "neutro",
  negativo: "negativo",
}

/** Ultime 50 recensioni di un sito, dalla più recente (spec Fonti intelligenti §6). */
export default function ReviewsDialog({ domain }: { domain: string }) {
  const reviews = useQuery({
    queryKey: [K.reviews, domain],
    queryFn: () =>
      SourcesService.listReviews({ path: { domain } }).then((r) => r.data),
  })
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button
          size="sm"
          variant="ghost"
          aria-label={`Recensioni di ${domain}`}
        >
          Recensioni
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Recensioni di {domain}</DialogTitle>
        </DialogHeader>
        {(reviews.data ?? []).length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Nessuna recensione raccolta: usa «Valuta recensioni».
          </p>
        ) : (
          <ul className="flex flex-col gap-3 text-sm">
            {(reviews.data ?? []).map((r) => (
              <li key={r.id} className="border-b pb-2">
                <div className="text-muted-foreground">
                  {r.published_at ?? "data n.d."} · {r.origin_site}
                  {r.tone ? ` · ${TONE[r.tone] ?? r.tone}` : ""}
                </div>
                <p>{r.excerpt}</p>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="underline"
                >
                  Originale
                </a>
              </li>
            ))}
          </ul>
        )}
      </DialogContent>
    </Dialog>
  )
}
