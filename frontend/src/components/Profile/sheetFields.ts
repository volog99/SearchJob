// Adattato da Resume-Matcher/apps/frontend/components/builder/forms/generic-item-form.tsx (Apache-2.0):
// un solo modulo guidato da una tabella dei campi (tipo, etichetta italiana, limite) invece di un file per
// sezione. Scheda compilata a mano, spec 2026-11-10 §1. Nessun campo è obbligatorio: vuoto = null.
import { z } from "zod"

export const SHORT = 200
export const LONG = 2000
export const MAX_POINTS = 30

export type FieldKind =
  | "text"
  | "textarea"
  | "email"
  | "tel"
  | "month"
  | "date"
  | "select"
  | "points"
  | "categories"
  | "catalog"
  | "switch"
  | "current"

export type FieldSpec = {
  name: string
  label: string
  kind: FieldKind
  max?: number
  options?: string[]
  hint?: string
  catalog?: string // «catalog»: valore scelto dal catalogo (o scritto); «categories»: descrizioni delle voci
}

export const LIST_SECTIONS = [
  "work",
  "education",
  "skills",
  "languages",
  "certificates",
  "patenti",
  "attestati",
  "albi",
] as const
export type ListSection = (typeof LIST_SECTIONS)[number]

/** Nome della voce nei titoli: «Aggiungi esperienza», «Modifica esperienza». */
export const ITEM_NAME: Record<ListSection, string> = {
  work: "esperienza",
  education: "studio",
  skills: "competenza",
  languages: "lingua",
  certificates: "certificazione",
  patenti: "patente",
  attestati: "attestato",
  albi: "albo",
}

// Albi e cittadinanza servono solo ai requisiti dei concorsi, sul PC: non vanno mai all'AI in cloud (T9)
const LOCAL_ONLY = "Resta sul PC: serve per i requisiti dei concorsi"

const LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2", "Madrelingua"]
// art. 116 del Codice della Strada (catalogo `patenti` per le descrizioni)
const CATEGORIES = [..."AM A1 A2 A B1 B BE C1 C1E C CE D1 D1E D DE".split(" ")]

export const FIELDS: Record<ListSection, FieldSpec[]> = {
  work: [
    { name: "name", label: "Azienda", kind: "text" },
    { name: "position", label: "Ruolo", kind: "text" },
    { name: "location", label: "Luogo", kind: "text" },
    { name: "contract", label: "Tipo di contratto", kind: "text" },
    { name: "startDate", label: "Dal", kind: "month" },
    { name: "endDate", label: "Al", kind: "month" },
    { name: "current", label: "Lavoro qui ancora", kind: "current" },
    { name: "summary", label: "Descrizione", kind: "textarea", max: LONG },
    {
      name: "highlights",
      label: "Cosa facevi",
      kind: "points",
      hint: "Un punto per riga",
    },
  ],
  education: [
    { name: "institution", label: "Scuola o ente", kind: "text" },
    { name: "studyType", label: "Titolo", kind: "text" },
    { name: "area", label: "Indirizzo o materia", kind: "text" },
    { name: "startDate", label: "Dal", kind: "month" },
    { name: "endDate", label: "Al", kind: "month" },
    { name: "score", label: "Voto", kind: "text" },
  ],
  skills: [
    { name: "name", label: "Nome", kind: "text" },
    { name: "level", label: "Livello", kind: "text" },
    { name: "keywords", label: "Parole chiave", kind: "points" },
  ],
  languages: [
    { name: "language", label: "Lingua", kind: "catalog", catalog: "lingue" },
    { name: "fluency", label: "Livello", kind: "select", options: LEVELS },
  ],
  certificates: [
    { name: "name", label: "Nome", kind: "text" },
    { name: "issuer", label: "Ente", kind: "text" },
    { name: "date", label: "Data", kind: "date" },
  ],
  patenti: [
    {
      name: "categorie",
      label: "Categorie",
      kind: "categories",
      options: CATEGORIES,
      catalog: "patenti",
    },
    { name: "cqc", label: "CQC", kind: "switch" },
    { name: "scadenza", label: "Scadenza", kind: "date" },
  ],
  attestati: [
    { name: "nome", label: "Nome", kind: "text" },
    { name: "ente", label: "Ente", kind: "text" },
    { name: "data", label: "Data", kind: "date" },
    {
      name: "durata",
      label: "Durata",
      kind: "text",
      hint: "Per esempio 4 ore",
    },
    {
      name: "esito",
      label: "Esito",
      kind: "text",
      hint: "Per esempio positivo",
    },
    {
      name: "numero",
      label: "Numero",
      kind: "text",
      hint: "Quello stampato sull'attestato",
    },
    { name: "scadenza", label: "Scadenza", kind: "date" },
  ],
  albi: [
    {
      name: "nome",
      label: "Albo o ordine",
      kind: "text",
      hint: "Per esempio Ordine degli Ingegneri",
    },
    { name: "provincia", label: "Provincia", kind: "text" },
    {
      name: "numero",
      label: "Numero d'iscrizione",
      kind: "text",
      hint: LOCAL_ONLY,
    },
  ],
}

export const BASICS_FIELDS: FieldSpec[] = [
  { name: "name", label: "Nome e cognome", kind: "text" },
  { name: "email", label: "Email", kind: "email" },
  { name: "phone", label: "Telefono", kind: "tel" },
  { name: "city", label: "Comune", kind: "text" },
  { name: "label", label: "Titolo professionale", kind: "text" },
  { name: "birthDate", label: "Data di nascita", kind: "date" },
  {
    name: "citizenship",
    label: "Cittadinanza",
    kind: "text",
    hint: LOCAL_ONLY,
  },
  {
    name: "summary",
    label: "Presentazione breve",
    kind: "textarea",
    max: LONG,
  },
]

export const AVAILABILITY_FIELDS: FieldSpec[] = [
  {
    name: "value",
    label: "Disponibilità",
    kind: "text",
    hint: "Esempi: subito, turni, weekend",
  },
]

export type FormValues = Record<string, unknown>
type Item = Record<string, unknown>

const text = (v: unknown) =>
  typeof v === "string" ? v : v == null ? "" : String(v)
const clean = (v: unknown) => text(v).trim() || null

export function toFormValues(fields: FieldSpec[], item: Item): FormValues {
  const out: FormValues = {}
  for (const f of fields) {
    const v =
      f.name === "city"
        ? (item.location as Item | undefined)?.city
        : item[f.name]
    if (f.kind === "points")
      out[f.name] = (Array.isArray(v) ? v : []).map((t) => ({ text: text(t) }))
    else if (f.kind === "categories") out[f.name] = Array.isArray(v) ? v : []
    else if (f.kind === "switch") out[f.name] = Boolean(v)
    else if (f.kind === "current")
      out[f.name] = Boolean(clean(item.startDate)) && !clean(item.endDate)
    else out[f.name] = text(v)
  }
  return out
}

export function toPayload(fields: FieldSpec[], values: FormValues): Item {
  const out: Item = {}
  for (const f of fields) {
    const v = values[f.name]
    if (f.kind === "points")
      out[f.name] = ((v as { text: string }[]) ?? [])
        .map((p) => p.text.trim())
        .filter(Boolean)
    else if (f.kind === "categories") out[f.name] = (v as string[]) ?? []
    else if (f.kind === "switch") out[f.name] = Boolean(v)
    else if (f.kind !== "current") out[f.name] = clean(v)
  }
  if (values.current) out.endDate = null
  return out
}

export function isEmptyItem(payload: Item): boolean {
  return !Object.values(payload).some((v) =>
    Array.isArray(v) ? v.length > 0 : v !== null && v !== false,
  )
}

/** La voce come la vede l'utente, senza provenienza: il server la confronta con quella attuale (409). */
export function itemBefore(item: Item): Item {
  const { source: _, ...rest } = item
  return rest
}

const tooLong = (n: number) => `Testo troppo lungo (massimo ${n} caratteri)`
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

export function schemaFor(fields: FieldSpec[]) {
  const shape: Record<string, z.ZodType> = {}
  for (const f of fields) {
    const max = f.max ?? SHORT
    if (f.kind === "points")
      shape[f.name] = z
        .array(z.object({ text: z.string().max(SHORT, tooLong(SHORT)) }))
        .max(MAX_POINTS, `Troppi elementi (massimo ${MAX_POINTS})`)
    else if (f.kind === "categories") shape[f.name] = z.array(z.string())
    else if (f.kind === "switch" || f.kind === "current")
      shape[f.name] = z.boolean()
    else if (f.kind === "email")
      shape[f.name] = z
        .string()
        .max(max, tooLong(max))
        .refine(
          (v) => !v.trim() || EMAIL.test(v.trim()),
          "Controlla l'email (esempio: nome@dominio.it)",
        )
    else shape[f.name] = z.string().max(max, tooLong(max))
  }
  return z.object(shape)
}

/** Un valore salvato in un altro formato (es. «2022» da un documento) resta un campo di testo: niente perdite. */
export function inputType(kind: FieldKind, initial: string): string {
  const pattern =
    kind === "month"
      ? /^\d{4}-\d{2}$/
      : kind === "date"
        ? /^\d{4}-\d{2}-\d{2}$/
        : null
  if (!pattern) return kind === "email" || kind === "tel" ? kind : "text"
  return initial && !pattern.test(initial) ? "text" : kind
}

export function basicsPayload(values: FormValues): Item {
  return {
    name: clean(values.name),
    label: clean(values.label),
    email: clean(values.email),
    phone: clean(values.phone),
    summary: clean(values.summary),
    birthDate: clean(values.birthDate),
    citizenship: clean(values.citizenship),
    location: { city: clean(values.city) },
  }
}

/** I campi di una voce cambiati a mano dopo la lettura, con l'etichetta italiana («inserito a mano», F39). */
export function manualFieldLabels(
  section: ListSection,
  item: { manual_fields?: string[] },
): string[] {
  const marked = new Set(item.manual_fields ?? [])
  return FIELDS[section].filter((f) => marked.has(f.name)).map((f) => f.label)
}

/** Annulla di una modifica: l'elenco da rimettere (la voce com'era, con la sua provenienza). Se si passa la scheda di
 * adesso (`current`), la voce deve essere ancora quella appena salvata: se nel frattempo è cambiata (un documento
 * letto, un'altra modifica) null, e non si scrive niente alla cieca. */
export function undoItemPlan(
  section: ListSection,
  index: number,
  original: Item,
  saved: unknown,
  current: unknown = saved,
): Item[] | null {
  const pick = (sheet: unknown) =>
    (sheet as Record<string, unknown> | null)?.[section]
  const list = pick(current)
  const was = pick(saved)
  if (!Array.isArray(list) || !Array.isArray(was)) return null
  if (index < 0 || index >= list.length || list.length !== was.length)
    return null
  if (JSON.stringify(list[index]) !== JSON.stringify(was[index])) return null
  return list.map((it, n) => (n === index ? original : (it as Item)))
}

/** Chiave del campo in `basics.manual_fields` (il comune sta in `location`). */
export const manualKey = (name: string) =>
  name === "city" ? "location.city" : name

export function showUseProfileName(
  name: string | undefined,
  profileName: string | undefined,
): boolean {
  return !name?.trim() && Boolean(profileName?.trim())
}

export type EditTarget =
  | { kind: "basics" }
  | { kind: "disponibilita" }
  | { kind: "item"; section: ListSection; index?: number }

/** `/profilo?modifica=<sezione>`: apre il modulo; valori sconosciuti ignorati. */
export function editTarget(key: string | undefined): EditTarget | null {
  if (key === "basics" || key === "disponibilita") return { kind: key }
  if ((LIST_SECTIONS as readonly string[]).includes(key ?? ""))
    return { kind: "item", section: key as ListSection }
  return null
}

/** «Cosa contiene questo documento?» (documenti non leggibili). */
export const MANUAL_CHOICES: { key: string; label: string }[] = [
  { key: "work", label: "Esperienza" },
  { key: "education", label: "Studi" },
  { key: "attestati", label: "Attestato" },
  { key: "patenti", label: "Patente" },
  { key: "languages", label: "Lingua" },
  { key: "certificates", label: "Certificato" },
  { key: "basics", label: "Dati personali" },
]

const MONTHS = [
  "gennaio",
  "febbraio",
  "marzo",
  "aprile",
  "maggio",
  "giugno",
  "luglio",
  "agosto",
  "settembre",
  "ottobre",
  "novembre",
  "dicembre",
]

/** «2022-03-15» come «15 marzo 2022» (anche «marzo 2022» e «2022»); ciò che non è una data resta com'è. */
export function italianDate(value: string | null | undefined): string {
  if (!value) return ""
  const m = /^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$/.exec(value.trim())
  if (!m) return value
  const [, year, month, day] = m
  if (!month) return year
  const name = MONTHS[Number(month) - 1]
  if (!name) return value
  if (!day) return `${name} ${year}`
  const d = Number(day)
  const real = new Date(Date.UTC(Number(year), Number(month) - 1, d))
  return real.getUTCDate() === d ? `${d} ${name} ${year}` : value
}
