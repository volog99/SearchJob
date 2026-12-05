// Allegati dell'annuncio (spec JS e formati §6): i link a PDF, Word, fogli e immagini della pagina dell'annuncio si
// cercano solo su richiesta e si salvano nei Documenti uno alla volta, dopo il controllo del contenuto sul server.
// Un errore (macro, robots.txt, sito che non risponde) resta sotto il suo allegato.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Check, Paperclip } from "lucide-react"
import { useState } from "react"

import {
  type JobAttachment,
  type JobAttachmentsOut,
  JobAttachmentsService,
} from "@/client"
import { Button } from "@/components/ui/button"
import { errorText } from "@/lib/errorText"
import { K, profileKey } from "@/lib/queryKeys"

export default function JobAttachments({
  profileId,
  jobId,
  hasUrl,
}: {
  profileId: string
  jobId: string
  hasUrl: boolean
}) {
  const queryClient = useQueryClient()
  const key = [K.jobAttachments, profileId, jobId]
  const path = { profile_id: profileId, job_id: jobId }
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState<string | null>(null)
  const { data } = useQuery({
    queryKey: key,
    queryFn: () =>
      JobAttachmentsService.jobAttachments({ path }).then((r) => r.data),
    enabled: Boolean(profileId && jobId),
    meta: { errorToast: false }, // un aiuto in più: se manca, il dettaglio resta com'è
  })
  const search = useMutation({
    mutationFn: () =>
      JobAttachmentsService.searchJobAttachments({ path }).then((r) => r.data),
    onSuccess: (out) => {
      setErrors({})
      queryClient.setQueryData(key, out)
    },
    meta: { errorToast: false }, // l'errore resta qui sotto
  })
  const save = useMutation({
    mutationFn: (url: string) =>
      JobAttachmentsService.saveJobAttachment({ path, body: { url } }).then(
        (r) => r.data,
      ),
    onMutate: (url) => {
      setSaving(url)
      setErrors(({ [url]: _, ...rest }) => rest)
    },
    onSuccess: (saved: JobAttachment) => {
      queryClient.setQueryData<JobAttachmentsOut>(key, (old) =>
        old
          ? {
              ...old,
              items: old.items.map((i) => (i.url === saved.url ? saved : i)),
            }
          : old,
      )
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "archive"),
      })
    },
    onError: (err, url) => setErrors((e) => ({ ...e, [url]: errorText(err) })),
    onSettled: () => setSaving(null),
  })
  const items = data?.items ?? []
  if (!hasUrl && !items.length) return null
  return (
    <section
      aria-labelledby="allegati-annuncio"
      className="flex flex-col gap-2"
      data-testid="allegati-annuncio"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 id="allegati-annuncio" className="text-sm font-semibold">
          Allegati
        </h3>
        {hasUrl && (
          <Button
            size="sm"
            variant="outline"
            className="ml-auto"
            disabled={search.isPending}
            onClick={() => search.mutate()}
          >
            <Paperclip className="size-4" />
            {data?.searched ? "Cerca di nuovo" : "Cerca allegati nella pagina"}
          </Button>
        )}
      </div>
      {search.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(search.error)}
        </p>
      )}
      {data?.searched && !items.length && (
        <p className="text-sm text-muted-foreground">
          Nessun allegato trovato nella pagina dell'annuncio.
        </p>
      )}
      {items.length > 0 && (
        <ul className="flex flex-col gap-2 text-sm">
          {items.map((a) => (
            <li
              key={a.url ?? a.document_id ?? a.name}
              className="flex flex-col gap-1"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="min-w-0 truncate font-medium">
                  {a.label ?? a.name}
                </span>
                {a.label && a.label !== a.name && (
                  <span className="truncate text-muted-foreground">
                    {a.name}
                  </span>
                )}
                {a.document_id ? (
                  <Link
                    to="/profilo"
                    className="ml-auto inline-flex items-center gap-1 text-success hover:underline"
                  >
                    <Check className="size-4" />
                    Nei documenti
                  </Link>
                ) : (
                  a.url && (
                    <Button
                      size="sm"
                      variant="outline"
                      className="ml-auto"
                      disabled={saving !== null}
                      onClick={() => a.url && save.mutate(a.url)}
                    >
                      {saving === a.url ? "Salvo…" : "Salva nei documenti"}
                    </Button>
                  )
                )}
              </div>
              {a.url && errors[a.url] && (
                <p role="alert" className="text-xs text-destructive">
                  {errors[a.url]}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      {items.some((a) => !a.document_id) && (
        <p className="text-xs text-muted-foreground">
          I file si controllano prima di salvarli (niente macro, programmi o
          contenuti attivi) e restano sul computer, cifrati.
        </p>
      )}
    </section>
  )
}
