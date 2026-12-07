// Affidabilità dell'azienda (spec Funzioni prima del collaudo §2.7): partita IVA scritta e rimando all'Albo.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Copy, ExternalLink } from "lucide-react"
import { toast } from "sonner"

import { JobsService, type VatCheck } from "@/client"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

function viesText(check: VatCheck) {
  if (check.status === "occupato")
    return "Il servizio europeo VIES è occupato o non raggiungibile: riprova più tardi."
  const when = formatDate(check.checked_at)
  const who = [check.name, check.city].filter(Boolean).join(", ")
  const result =
    check.status === "non_iscritta_vies"
      ? "Non iscritta al VIES (in Italia è facoltativo): non dice se l'azienda è attiva."
      : `Iscritta al VIES${who ? `: ${who}` : ""}.`
  return check.stale
    ? `VIES non risponde: ultimo esito del ${when}. ${result}`
    : `${result} Controllo del ${when}.`
}

export default function CompanyCheck({
  profileId,
  jobId,
}: {
  profileId: string
  jobId: string
}) {
  const queryClient = useQueryClient()
  const key = [K.jobCompany, profileId, jobId]
  const path = { profile_id: profileId, job_id: jobId }
  const { data } = useQuery({
    queryKey: key,
    queryFn: async () => (await JobsService.jobCompany({ path })).data,
    // aiuto in più: se non si carica il riquadro non compare, senza avvisi sopra la scheda
    meta: { errorToast: false },
  })
  const vies = useMutation({
    mutationFn: async () => (await JobsService.checkCompany({ path })).data,
    meta: { errorToast: false }, // l'errore resta nel riquadro
    onSuccess: (out) => queryClient.setQueryData(key, out),
  })
  // niente da controllare (anche annuncio vuoto): nessun blocco
  if (!data || (!data.vat && typeof data.agency !== "string")) return null
  const agency = data.agency
  const retry = data.check?.status === "occupato" || Boolean(data.check?.stale)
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
      {data.vat && (!data.check || retry) && (
        <Button
          variant="outline"
          size="sm"
          className="self-start"
          disabled={vies.isPending}
          onClick={() => vies.mutate()}
        >
          {vies.isPending
            ? "Controllo…"
            : retry
              ? "Riprova"
              : "Controlla la partita IVA"}
        </Button>
      )}
      <p className="text-sm empty:hidden" role="status">
        {data.check && viesText(data.check)}
        {data.name_differs &&
          " Il nome registrato è diverso da quello dell'annuncio (può essere normale: ragione sociale o nome del gruppo)."}
      </p>
      {vies.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(vies.error)}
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
