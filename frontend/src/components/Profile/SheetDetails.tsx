// Tutto quello che c'è nella scheda, sezione per sezione, con la provenienza di ogni voce (spec Fase 9 §3).
import { useQuery } from "@tanstack/react-query"

import { DocumentsService } from "@/client"
import { OPEN_DOCUMENT } from "./documentKind"

type Source = { document_id?: string | null; manual?: boolean }
type Item = Record<string, unknown> & { source?: Source }
type Sheet = Record<string, unknown> & {
  basics?: Record<string, unknown> & { location?: Record<string, string> }
  disponibilita?: string
}

const join = (...parts: unknown[]) =>
  parts.filter((p) => p !== undefined && p !== null && p !== "").join(" · ")
const period = (i: Item) =>
  i.startDate || i.endDate
    ? `${i.startDate ?? "?"} – ${i.endDate ?? "oggi"}`
    : ""

const SECTIONS: { key: string; title: string; line: (i: Item) => string }[] = [
  {
    key: "work",
    title: "Esperienze",
    line: (i) =>
      join(
        [i.position, i.name].filter(Boolean).join(" — "),
        i.location,
        i.contract,
        period(i),
      ),
  },
  {
    key: "education",
    title: "Istruzione",
    line: (i) =>
      join(
        [i.studyType, i.area].filter(Boolean).join(" "),
        i.institution,
        period(i),
        i.score,
      ),
  },
  {
    key: "skills",
    title: "Competenze",
    line: (i) => join(i.name, i.level),
  },
  {
    key: "languages",
    title: "Lingue",
    line: (i) => join(i.language, i.fluency),
  },
  {
    key: "patenti",
    title: "Patenti",
    line: (i) =>
      join(
        `Patente ${((i.categorie as string[]) ?? []).join(", ")}${i.cqc ? " + CQC" : ""}`,
        i.scadenza && `scade ${i.scadenza}`,
      ),
  },
  {
    key: "attestati",
    title: "Attestati",
    line: (i) =>
      join(i.nome, i.ente, i.data, i.scadenza && `scade ${i.scadenza}`),
  },
  {
    key: "certificates",
    title: "Certificazioni",
    line: (i) => join(i.name, i.issuer, i.date),
  },
]

function Origin({
  source,
  names,
}: {
  source?: Source
  names: Record<string, string>
}) {
  const id = source?.document_id
  if (!id)
    return (
      <span className="text-xs text-muted-foreground">
        {source?.manual ? "inserito da te" : "documento eliminato"}
      </span>
    )
  const name = names[id] ?? "documento"
  return (
    <button
      type="button"
      className="text-xs text-primary hover:underline"
      onClick={() =>
        window.dispatchEvent(
          new CustomEvent(OPEN_DOCUMENT, { detail: { id, name } }),
        )
      }
    >
      da: {name}
    </button>
  )
}

export default function SheetDetails({
  sheet,
  profileId,
}: {
  sheet: Sheet
  profileId: string
}) {
  const docs = useQuery({
    queryKey: ["profile", profileId, "documents"],
    queryFn: () =>
      DocumentsService.listDocuments({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const names = Object.fromEntries(
    (docs.data ?? []).map((d) => [d.id, d.archive_name ?? d.original_name]),
  )
  const b = sheet.basics ?? {}
  const personal: [string, unknown][] = [
    ["Nome", b.name],
    ["Profilo", b.label],
    ["Email", b.email],
    ["Telefono", b.phone],
    ["Data di nascita", b.birthDate],
    ["Comune", b.location?.city],
  ]
  return (
    <div className="flex flex-col gap-4" data-testid="scheda-completa">
      <section>
        <h3 className="mb-1 text-sm font-semibold text-muted-foreground">
          Dati personali
        </h3>
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-0.5 text-sm">
          {personal.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="min-w-0 break-words">
                {value ? String(value) : "—"}
              </dd>
            </div>
          ))}
        </dl>
      </section>
      {SECTIONS.map(({ key, title, line }) => {
        const items = (sheet[key] as Item[] | undefined) ?? []
        return (
          <section key={key}>
            <h3 className="mb-1 text-sm font-semibold text-muted-foreground">
              {title}
            </h3>
            {items.length === 0 ? (
              <p className="text-sm text-muted-foreground">—</p>
            ) : (
              <ul className="flex flex-col gap-0.5 text-sm">
                {items.map((i, n) => (
                  <li
                    key={`${key}-${n}`}
                    className="flex flex-wrap items-baseline gap-x-2"
                  >
                    <span className="min-w-0 break-words">
                      {line(i) || "—"}
                    </span>
                    <Origin source={i.source} names={names} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        )
      })}
      <section>
        <h3 className="mb-1 text-sm font-semibold text-muted-foreground">
          Disponibilità
        </h3>
        <p className="text-sm">{sheet.disponibilita || "—"}</p>
      </section>
    </div>
  )
}
