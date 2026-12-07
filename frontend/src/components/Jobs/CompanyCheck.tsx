// Affidabilità dell'azienda (spec Funzioni prima del collaudo §2.7): partita IVA scritta e rimando all'Albo.
import { useQuery } from "@tanstack/react-query"
import { Copy, ExternalLink } from "lucide-react"
import { toast } from "sonner"

import { JobsService } from "@/client"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"

export default function CompanyCheck({
  profileId,
  jobId,
}: {
  profileId: string
  jobId: string
}) {
  const { data } = useQuery({
    queryKey: [K.jobCompany, profileId, jobId],
    queryFn: async () =>
      (
        await JobsService.jobCompany({
          path: { profile_id: profileId, job_id: jobId },
        })
      ).data,
  })
  // niente da controllare (anche annuncio vuoto): nessun blocco
  if (!data || (!data.vat && typeof data.agency !== "string")) return null
  const agency = data.agency
  return (
    <section
      className="flex flex-col gap-2 border-t pt-4"
      aria-labelledby="controlli-azienda"
    >
      <h3 id="controlli-azienda" className="text-sm font-semibold">
        Controlla l'azienda
      </h3>
      {data.vat && (
        <p className="text-sm text-foreground-secondary">
          Partita IVA nell'annuncio:{" "}
          <span className="font-mono tabular-nums">{data.vat}</span>
        </p>
      )}
      {typeof agency === "string" && (
        <>
          <p className="text-sm text-foreground-secondary">
            Annuncio di un'agenzia per il lavoro: deve essere iscritta all'Albo
            del Ministero del Lavoro. La ricerca si fa a mano sul sito.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline" size="sm">
              <a href={data.albo_url} target="_blank" rel="noreferrer">
                <ExternalLink className="size-4" /> Apri l'Albo
              </a>
            </Button>
            {agency && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  navigator.clipboard
                    ?.writeText(agency)
                    .then(() => toast.success("Nome copiato"))
                    .catch(() => toast.error("Non sono riuscito a copiare"))
                }
              >
                <Copy className="size-4" /> Copia «{agency}»
              </Button>
            )}
          </div>
        </>
      )}
    </section>
  )
}
