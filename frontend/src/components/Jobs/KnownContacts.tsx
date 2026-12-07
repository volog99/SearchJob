// «Chi conosco in questa azienda» nel dettaglio dell'annuncio (spec connettori e carriera §2.6): contatti della
// rubrica nella stessa azienda, il legame più forte prima, con la bozza di richiesta di segnalazione.
// L'AI scrive solo la bozza (senza nome né recapiti del contatto); l'invio lo fa l'utente. Senza contatti non compare.
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import { ContactsService, type KnownContact } from "@/client"
import {
  isNetwork,
  NETWORK_LABEL,
  profileLink,
} from "@/components/Contacts/contactRows"
import { TIES } from "@/components/Contacts/Relationship"
import WriteEmailDialog from "@/components/Contacts/WriteEmailDialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"

/** Contatti della rubrica nella stessa azienda dell'annuncio (la stessa lettura serve al dettaglio delle candidature). */
export function useKnownContacts(profileId: string, jobId: string) {
  return useQuery({
    queryKey: [K.knownContacts, profileId, jobId],
    queryFn: () =>
      ContactsService.knownContacts({
        path: { profile_id: profileId, job_id: jobId },
      }).then((r) => r.data),
    enabled: Boolean(profileId && jobId),
    meta: { errorToast: false }, // un aiuto in più: se manca, il dettaglio resta com'è
  })
}

export default function KnownContacts({
  profileId,
  jobId,
  jobTitle,
}: {
  profileId: string
  jobId: string
  jobTitle?: string | null
}) {
  const [asking, setAsking] = useState<KnownContact | null>(null)
  const { data } = useKnownContacts(profileId, jobId)
  if (!data?.length) return null
  return (
    <section aria-labelledby="chi-conosco" className="flex flex-col gap-2">
      <h3 id="chi-conosco" className="text-sm font-semibold">
        Chi conosco in questa azienda
      </h3>
      <ul className="flex flex-col gap-2 text-sm">
        {data.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-2">
            <Link
              to="/contatti"
              search={{ c: c.id, rete: isNetwork(c) || undefined }}
              className="min-w-0 truncate font-medium hover:underline"
            >
              {c.title}
            </Link>
            {isNetwork(c) && <Badge variant="outline">{NETWORK_LABEL}</Badge>}
            <span className="text-muted-foreground">
              {[
                c.role,
                c.tie_strength ? TIES[c.tie_strength] : null,
                c.last_contact
                  ? `sentito il ${formatDate(c.last_contact)}`
                  : null,
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
            {!c.email && (
              <span
                id={`senza-email-${c.id}`}
                className="ml-auto text-xs text-muted-foreground"
              >
                Senza email
                {profileLink(c.linkedin_url) && (
                  <>
                    {": "}
                    <a
                      href={profileLink(c.linkedin_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline"
                    >
                      scrivigli su LinkedIn
                    </a>
                  </>
                )}
              </span>
            )}
            <Button
              size="sm"
              variant="outline"
              className={c.email ? "ml-auto" : undefined}
              disabled={!c.email}
              aria-describedby={c.email ? undefined : `senza-email-${c.id}`}
              onClick={() => setAsking(c)}
            >
              Chiedi una segnalazione
            </Button>
          </li>
        ))}
      </ul>
      {asking && (
        <WriteEmailDialog
          key={asking.id}
          contactId={asking.id}
          bounced={asking.email_bounced}
          open
          onOpenChange={(o) => !o && setAsking(null)}
          jobId={jobId}
          jobTitle={jobTitle}
        />
      )}
    </section>
  )
}
