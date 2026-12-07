import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { type ReactNode, useEffect, useState } from "react"

import { CompaniesService, type CompanyRow } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import AgencyBox from "./AgencyBox"
import { atsName } from "./overview"

function Section({
  title,
  count,
  children,
}: {
  title: string
  count?: number
  children: ReactNode
}) {
  return (
    <section className="border-b" aria-label={title}>
      <div className="flex items-center gap-2 px-4 pt-3 pb-1">
        <h3 className="text-sm font-semibold">{title}</h3>
        {count !== undefined && (
          <span className="text-muted-foreground text-sm">{count}</span>
        )}
      </div>
      {children}
    </section>
  )
}

const Empty = ({ children }: { children: ReactNode }) => (
  <p className="text-muted-foreground px-4 pb-3 text-sm">{children}</p>
)

/** Una riga che porta altrove: titolo e riga di dettaglio, senza link finti. */
function Item({
  link,
  title,
  detail,
  lead,
}: {
  link: ReactNode
  title: string
  detail?: string
  lead?: ReactNode
}) {
  return (
    <div className="flex min-h-11 items-center gap-3 px-4 text-sm">
      {lead}
      <div className="min-w-0 flex-1">
        <div className="truncate font-medium">{title}</div>
        {detail && (
          <div className="text-muted-foreground truncate text-xs">{detail}</div>
        )}
      </div>
      {link}
    </div>
  )
}

/** Scheda dell'azienda (prototipo F45-F47): agenzia, annunci, candidature, contatti, moduli online, note, esclusione. */
export default function CompanyCard({
  row,
  profileId,
}: {
  row: CompanyRow
  profileId: string
}) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const [notes, setNotes] = useState(row.notes ?? "")
  const [saved, setSaved] = useState(row.notes ?? "")
  // un'altra azienda, o le note cambiate dal server: il campo riparte da quelle
  // biome-ignore lint/correctness/useExhaustiveDependencies: solo al cambio di azienda o di note salvate
  useEffect(() => {
    setNotes(row.notes ?? "")
    setSaved(row.notes ?? "")
  }, [row.key, row.notes])
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.companyOverview] })
  /** Un'azienda che finora era solo un nome negli annunci ha bisogno di una riga per note ed esclusione. */
  const companyId = async () =>
    row.company_id ??
    (
      await CompaniesService.ensureCompany({
        path: { profile_id: profileId },
        body: { name: row.name },
      })
    ).data?.id ??
    ""
  const saveNotes = useMutation({
    mutationFn: async (text: string) =>
      CompaniesService.setNotes({
        path: { company_id: await companyId() },
        body: { notes: text },
      }),
    onSuccess: () => {
      setSaved(notes.trim())
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const exclude = useMutation({
    mutationFn: async () =>
      row.excluded
        ? CompaniesService.unblockCompany({
            path: { company_id: await companyId() },
          })
        : CompaniesService.blockCompany({
            path: { company_id: await companyId() },
            body: { reason: "blacklist" },
          }),
    onSuccess: () => {
      showSuccessToast(
        row.excluded
          ? `${row.name} torna tra le aziende proposte`
          : `${row.name} esclusa: non te la propongo più`,
      )
      refresh()
      queryClient.invalidateQueries({ queryKey: [K.companies] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const place = [row.sector, row.municipality].filter(Boolean).join(" · ")
  return (
    <aside
      aria-label="Azienda selezionata"
      className="bg-card sticky top-4 max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-lg border"
    >
      <div className="border-b p-4">
        <div className="flex items-center gap-2">
          <h2 className="min-w-0 flex-1 truncate text-base leading-6 font-semibold">
            {row.name}
          </h2>
          {row.excluded && <Badge variant="destructive">Esclusa</Badge>}
        </div>
        {place && <div className="text-muted-foreground text-sm">{place}</div>}
      </div>
      <AgencyBox key={row.key} row={row} profileId={profileId} />
      <Section title="Annunci aperti" count={row.jobs.length}>
        {row.jobs.length ? (
          row.jobs.map((j) => (
            <Item
              key={j.id}
              title={j.title ?? "Annuncio"}
              detail={j.source}
              lead={
                <span className="text-muted-foreground w-7 font-mono text-xs">
                  {j.score}
                </span>
              }
              link={
                <Link
                  to="/annunci"
                  search={{ annuncio: j.id }}
                  className="text-sm underline-offset-2 hover:underline"
                  aria-label={`Apri l'annuncio ${j.title ?? ""}`}
                >
                  Apri
                </Link>
              }
            />
          ))
        ) : (
          <Empty>
            Nessun annuncio aperto ora.{" "}
            <Link to="/annunci" className="underline">
              Vai agli annunci
            </Link>
          </Empty>
        )}
      </Section>
      <Section title="Candidature" count={row.applications.length}>
        {row.applications.length ? (
          row.applications.map((a) => (
            <Item
              key={a.id}
              title={a.title ?? "Candidatura"}
              detail={[
                a.status,
                a.sent_at && `inviata il ${formatDate(a.sent_at)}`,
              ]
                .filter(Boolean)
                .join(" · ")}
              link={
                <Link
                  to="/candidature"
                  search={{ app: a.id }}
                  className="text-sm underline-offset-2 hover:underline"
                  aria-label={`Apri la candidatura ${a.title ?? ""}`}
                >
                  Apri
                </Link>
              }
            />
          ))
        ) : (
          <Empty>Nessuna candidatura.</Empty>
        )}
      </Section>
      <Section title="Contatti" count={row.contacts.length}>
        {row.contacts.length ? (
          row.contacts.map((c) => (
            <Item
              key={c.id}
              title={c.name ?? "Contatto senza nome"}
              detail={c.role ?? undefined}
              link={
                <Link
                  to="/contatti"
                  search={{ c: c.id }}
                  className="text-sm underline-offset-2 hover:underline"
                  aria-label={`Apri il contatto ${c.name ?? ""}`}
                >
                  Apri
                </Link>
              }
            />
          ))
        ) : (
          <Empty>
            Nessun contatto: lo aggiungo quando un annuncio o una risposta ne
            indica uno.
          </Empty>
        )}
      </Section>
      {row.forms.length > 0 && (
        <Section title="Moduli online" count={row.forms.length}>
          <ul className="px-4 pb-3 text-sm">
            {row.forms.map((f) => (
              <li key={`${f.system}-${f.tenant}`}>
                {atsName(f.system)}{" "}
                <span className="text-muted-foreground">({f.tenant})</span>
              </li>
            ))}
            <li className="text-muted-foreground mt-1 text-xs">
              Ne conosco già i campi: li compilo da solo e mi fermo su ognuno
              che non riconosco.
            </li>
          </ul>
        </Section>
      )}
      <div className="p-4">
        <label className="text-sm font-medium" htmlFor="azienda-note">
          Note e cosa hai sentito
        </label>
        <textarea
          id="azienda-note"
          className="mt-1 min-h-20 w-full rounded-md border bg-transparent px-2 py-1 text-sm"
          value={notes}
          placeholder="Cosa ricordare di questa azienda"
          onChange={(e) => setNotes(e.target.value)}
          onBlur={() => {
            if (notes.trim() !== saved.trim()) saveNotes.mutate(notes)
          }}
        />
        <p className="text-muted-foreground mt-1 text-xs">
          Si salvano quando esci dal campo e restano sul tuo PC.
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button
            size="sm"
            variant="outline"
            disabled={exclude.isPending}
            onClick={() => exclude.mutate()}
          >
            {row.excluded ? "Riporta nelle ricerche" : "Escludi dalle ricerche"}
          </Button>
          {row.excluded && (
            <span className="text-muted-foreground text-xs">
              Non la propongo tra le candidature spontanee.
            </span>
          )}
        </div>
      </div>
    </aside>
  )
}
