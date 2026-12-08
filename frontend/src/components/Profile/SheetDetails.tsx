// Tutto quello che c'è nella scheda, sezione per sezione, con la provenienza di ogni voce (spec Fase 9 §3).
// Ogni sezione si modifica a mano: «Modifica», «+ Aggiungi» e la matita su ogni voce (spec 2026-11-10 §1).
import { useQuery } from "@tanstack/react-query"
import { useNavigate, useSearch } from "@tanstack/react-router"
import { Pencil, Plus } from "lucide-react"
import { useState } from "react"

import { DocumentsService } from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { formatPeriod } from "@/lib/dates"
import { profileKey } from "@/lib/queryKeys"
import { OPEN_DOCUMENT } from "./documentKind"
import { lastEditLine, useLastEdit } from "./lastEdit"
import SheetEditor from "./SheetEditor"
import {
  type EditTarget,
  editTarget,
  ITEM_NAME,
  italianDate,
  type ListSection,
  manualFieldLabels,
  manualKey,
} from "./sheetFields"

type Source = {
  document_id?: string | null
  manual?: boolean
  origin?: "linkedin" | "europass" | null
}
const ORIGIN = { linkedin: "da LinkedIn", europass: "da Europass" }
type Item = Record<string, unknown> & { source?: Source }
type Sheet = Record<string, unknown> & {
  basics?: Record<string, unknown> & {
    location?: Record<string, string>
    manual_fields?: string[]
  }
  disponibilita?: string
}

function Title({
  title,
  action,
  onClick,
}: {
  title: string
  action: string
  onClick: () => void
}) {
  const add = action.startsWith("Aggiungi")
  return (
    <div className="mb-1 flex items-center justify-between gap-2">
      <h3 className="text-sm font-semibold text-muted-foreground">{title}</h3>
      <Button variant="ghost" size="sm" aria-label={action} onClick={onClick}>
        {add ? <Plus className="size-4" /> : <Pencil className="size-4" />}
        {add ? "Aggiungi" : "Modifica"}
      </Button>
    </div>
  )
}

const join = (...parts: unknown[]) =>
  parts.filter((p) => p !== undefined && p !== null && p !== "").join(" · ")
const text = (v: unknown) =>
  v === undefined || v === null || v === "" ? null : String(v)
const period = (i: Item) => formatPeriod(text(i.startDate), text(i.endDate)) // date italiane (G20)

const SECTIONS: {
  key: ListSection
  title: string
  line: (i: Item) => string
}[] = [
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
      join(
        i.nome,
        i.ente,
        italianDate(i.data as string | undefined),
        i.durata,
        i.esito,
        i.numero && `n. ${i.numero}`,
        i.scadenza && `scade ${italianDate(i.scadenza as string)}`,
      ),
  },
  {
    key: "certificates",
    title: "Certificazioni",
    line: (i) => join(i.name, i.issuer, i.date),
  },
  {
    key: "albi",
    title: "Albi e ordini professionali",
    line: (i) => join(i.nome, i.provincia, i.numero && `n. ${i.numero}`),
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
      <Badge tone="neutral">
        {source?.origin
          ? ORIGIN[source.origin]
          : source?.manual
            ? "inserito a mano"
            : "documento eliminato"}
      </Badge>
    )
  const name = names[id] ?? "documento"
  return (
    <button
      type="button"
      className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
      onClick={() =>
        window.dispatchEvent(
          new CustomEvent(OPEN_DOCUMENT, { detail: { id, name } }),
        )
      }
    >
      <Badge tone="ai">AI</Badge> da: {name}
    </button>
  )
}

/** F39: i campi cambiati a mano dopo la lettura, ognuno con il suo segno «inserito a mano». */
function ManualFields({ section, item }: { section: ListSection; item: Item }) {
  const labels = manualFieldLabels(
    section,
    item as { manual_fields?: string[] },
  )
  if (!labels.length) return null
  return (
    <span className="text-xs text-muted-foreground" data-testid="campi-a-mano">
      inserito a mano: {labels.join(", ")}
    </span>
  )
}

export default function SheetDetails({
  sheet,
  profileId,
  profileName,
}: {
  sheet: Sheet
  profileId: string
  profileName?: string
}) {
  const search = useSearch({ strict: false }) as { modifica?: string }
  const navigate = useNavigate()
  const [open, setOpen] = useState<EditTarget | null>(null)
  const target = open ?? editTarget(search.modifica)
  const close = () => {
    setOpen(null)
    if (search.modifica) navigate({ to: "/profilo", search: {}, replace: true })
  }
  const docs = useQuery({
    queryKey: profileKey(profileId, "documents"),
    queryFn: () =>
      DocumentsService.listDocuments({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const names = Object.fromEntries(
    (docs.data ?? []).map((d) => [d.id, d.archive_name ?? d.original_name]),
  )
  const last = useLastEdit()
  const b = sheet.basics ?? {}
  const manual = new Set(b.manual_fields ?? [])
  const personal: [string, string, unknown][] = [
    ["name", "Nome", b.name],
    ["label", "Profilo", b.label],
    ["email", "Email", b.email],
    ["phone", "Telefono", b.phone],
    ["birthDate", "Data di nascita", b.birthDate],
    ["citizenship", "Cittadinanza", b.citizenship],
    ["city", "Comune", b.location?.city],
  ]
  return (
    <div className="flex flex-col gap-4" data-testid="scheda-completa">
      {last && (
        <p
          className="flex flex-wrap items-center gap-2 text-sm text-foreground-secondary"
          data-testid="ultima-modifica"
          role="status"
        >
          <span>{lastEditLine(last)}</span>
          {last.undo && (
            <Button size="sm" variant="ghost" onClick={() => last.undo?.()}>
              Annulla
            </Button>
          )}
        </p>
      )}
      <section>
        <Title
          title="Dati personali"
          action="Modifica dati personali"
          onClick={() => setOpen({ kind: "basics" })}
        />
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-0.5 text-sm">
          {personal.map(([key, label, value]) => (
            <div key={key} className="contents">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="min-w-0 break-words">
                {value ? String(value) : "—"}
                {Boolean(value) && manual.has(manualKey(key)) && (
                  <span className="ml-2 text-xs text-muted-foreground">
                    inserito a mano
                  </span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </section>
      {SECTIONS.map(({ key, title, line }) => {
        const items = (sheet[key] as Item[] | undefined) ?? []
        return (
          <section key={key}>
            <Title
              title={title}
              action={`Aggiungi ${ITEM_NAME[key]}`}
              onClick={() => setOpen({ kind: "item", section: key })}
            />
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
                    {manualFieldLabels(key, i as { manual_fields?: string[] })
                      .length ? (
                      <ManualFields section={key} item={i} />
                    ) : (
                      <Origin source={i.source} names={names} />
                    )}
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-7 touch:size-10"
                      aria-label="Modifica voce"
                      onClick={() =>
                        setOpen({ kind: "item", section: key, index: n })
                      }
                    >
                      <Pencil className="size-3.5" />
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )
      })}
      <section>
        <Title
          title="Disponibilità"
          action="Modifica disponibilità"
          onClick={() => setOpen({ kind: "disponibilita" })}
        />
        <p className="text-sm">{sheet.disponibilita || "—"}</p>
      </section>
      <SheetEditor
        key={JSON.stringify(target)}
        target={target}
        sheet={sheet}
        profileId={profileId}
        profileName={profileName}
        onClose={close}
      />
    </div>
  )
}
