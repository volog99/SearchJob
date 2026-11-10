import type { ContactDetail } from "@/client"
import { formatDateTime } from "@/lib/dates"

const ORIGIN: Record<string, string> = {
  annuncio: "Annuncio",
  sito_aziendale: "Sito dell'azienda",
  risposta_email: "Risposta via email",
  manuale: "Inserito a mano",
}
const EVENT: Record<string, string> = {
  email_inviata: "Email inviata",
  email_ricevuta: "Email ricevuta",
  chiamata: "Chiamata",
  colloquio: "Colloquio",
  nota: "Nota",
}
const when = (v: string) => formatDateTime(v)

/** Da dove viene il contatto (origine di ogni dato) e storico dei contatti. */
export default function ContactHistory({ detail }: { detail: ContactDetail }) {
  return (
    <>
      <section className="flex flex-col gap-1 text-sm">
        <h3 className="font-semibold">Origine e collegamenti</h3>
        {detail.links.map((l) => (
          <div key={`${l.origin}-${l.found_at}`}>
            {ORIGIN[l.origin] ?? l.origin}
            {l.job_title && <> · annuncio «{l.job_title}»</>}
            {l.application_status && <> · candidatura {l.application_status}</>}
            {l.source_url && (
              <>
                {" · "}
                <a
                  href={l.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary underline"
                >
                  fonte
                </a>
              </>
            )}
            <span className="text-muted-foreground"> · {when(l.found_at)}</span>
          </div>
        ))}
        {!detail.links.length && (
          <p className="text-muted-foreground">Nessun collegamento.</p>
        )}
      </section>
      <section className="flex flex-col gap-1 text-sm">
        <h3 className="font-semibold">Storico</h3>
        {detail.events.map((e) => (
          <div key={e.id}>
            <span className="font-medium">{EVENT[e.kind] ?? e.kind}</span>
            {e.summary && <> — {e.summary}</>}
            <span className="text-muted-foreground"> · {when(e.at ?? "")}</span>
          </div>
        ))}
        {!detail.events.length && (
          <p className="text-muted-foreground">Ancora nessun contatto.</p>
        )}
      </section>
    </>
  )
}
