// Colonna di mezzo dello studio: l'editor della sezione scelta nell'indice (profilo, competenze, esperienze, lingue
// con livello QCER e le sezioni nuove). Le modifiche restano in bozza finché non si salva (spec Fase 11 §D.1, R6).
import { Link } from "@tanstack/react-router"
import { Plus, Trash2 } from "lucide-react"
import type { ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { EnrichScope } from "./EnrichDialog"
import { SECTION_LABEL } from "./SectionOrder"

export type Work = Record<string, unknown> & {
  name?: string
  position?: string
  highlights?: string[]
}
export type Language = Record<string, unknown> & {
  language?: string
  fluency?: string
}
export type Draft = {
  basics: Record<string, unknown> & { label?: string; summary?: string }
  work: Work[]
  languages: Language[]
}
export type ExtraItem = { title: string; text: string }
export type Settings = {
  order: string[]
  hidden: string[]
  highlight: string[]
  photo: boolean
  photo_document_id?: string | null
  pages?: 1 | 2
  extra?: Record<string, ExtraItem[]>
}

const MAX_HIGHLIGHT = 12
export const EXTRA_SECTIONS = [
  "projects",
  "volunteer",
  "publications",
  "interests",
  "references",
  "custom",
]
export const QCER = ["A1", "A2", "B1", "B2", "C1", "C2", "Madrelingua"]
const EXTRA_HELP: Record<string, [string, string]> = {
  projects: ["Nome del progetto", "Cosa hai fatto e con quale risultato"],
  volunteer: ["Dove", "Cosa facevi"],
  publications: ["Titolo", "Dove e quando è uscita"],
  interests: ["Interesse", "Una riga, se serve"],
  references: ["Persona", "Ruolo e contatto, solo se ti ha autorizzato"],
  custom: ["Titolo", "Testo"],
}

function Field({
  id,
  label,
  children,
}: {
  id: string
  label: string
  children: ReactNode
}) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  )
}

export default function StudioEditor({
  section,
  draft,
  settings,
  onDraft,
  onSettings,
  concrete,
}: {
  section: string
  draft: Draft
  settings: Settings
  onDraft: (d: Draft) => void
  onSettings: (s: Settings) => void
  concrete: (scope: EnrichScope) => ReactNode
}) {
  const setBasics = (key: string, value: string) =>
    onDraft({ ...draft, basics: { ...draft.basics, [key]: value } })
  const setPoints = (index: number, points: string[]) =>
    onDraft({
      ...draft,
      work: draft.work.map((w, i) =>
        i === index ? { ...w, highlights: points } : w,
      ),
    })
  if (section === "summary")
    return (
      <div className="flex flex-col gap-4">
        <Field id="cv-titolo" label="Titolo">
          <Input
            id="cv-titolo"
            value={draft.basics.label ?? ""}
            placeholder="Es. Carrellista e magazziniere"
            onChange={(e) => setBasics("label", e.target.value)}
          />
        </Field>
        <Field id="cv-profilo" label="Profilo">
          <textarea
            id="cv-profilo"
            className="min-h-32 rounded-md border bg-background p-2 text-sm"
            value={draft.basics.summary ?? ""}
            onChange={(e) => setBasics("summary", e.target.value)}
          />
        </Field>
      </div>
    )
  if (section === "skills")
    return (
      <Field
        id="cv-competenze"
        label={`Competenze in evidenza (con virgole, al massimo ${MAX_HIGHLIGHT})`}
      >
        <Input
          id="cv-competenze"
          value={settings.highlight.join(", ")}
          placeholder="Vuoto = tutte le competenze della scheda"
          onChange={(e) =>
            onSettings({
              ...settings,
              highlight: e.target.value
                .split(",")
                .map((s) => s.trimStart())
                .slice(0, MAX_HIGHLIGHT),
            })
          }
        />
      </Field>
    )
  if (section === "work")
    return (
      <div className="flex flex-col gap-4">
        {draft.work.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nessuna esperienza: si aggiungono dal{" "}
            <Link to="/profilo" className="underline">
              Profilo
            </Link>
            .
          </p>
        )}
        {draft.work.map((w, i) => (
          <fieldset key={`${w.name}-${i}`} className="flex flex-col gap-1">
            <legend className="text-sm font-medium">
              Esperienza:{" "}
              {[w.position, w.name].filter(Boolean).join(" — ") || "senza nome"}
            </legend>
            {(w.highlights ?? []).map((h, j) => (
              <div key={j} className="flex flex-wrap gap-1">
                <Input
                  className="min-w-0 flex-1"
                  aria-label={`Punto ${j + 1} di ${w.position || w.name || "esperienza"}`}
                  value={h}
                  onChange={(e) =>
                    setPoints(
                      i,
                      (w.highlights ?? []).map((x, k) =>
                        k === j ? e.target.value : x,
                      ),
                    )
                  }
                />
                {concrete({ esperienza: `exp_${i}`, punto: h })}
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Togli il punto"
                  onClick={() =>
                    setPoints(
                      i,
                      (w.highlights ?? []).filter((_, k) => k !== j),
                    )
                  }
                >
                  <Trash2 className="size-4" />
                </Button>
              </div>
            ))}
            <Button
              variant="outline"
              size="sm"
              className="self-start"
              onClick={() => setPoints(i, [...(w.highlights ?? []), ""])}
            >
              <Plus className="size-4" /> Aggiungi un punto
            </Button>
          </fieldset>
        ))}
      </div>
    )
  if (section === "languages")
    return (
      <div className="flex flex-col gap-3">
        {draft.languages.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Nessuna lingua: aggiungila qui sotto, il livello è facoltativo.
          </p>
        )}
        {draft.languages.map((l, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2">
            <Input
              className="min-w-0 flex-1"
              aria-label={`Lingua ${i + 1}`}
              value={l.language ?? ""}
              placeholder="Es. Inglese"
              onChange={(e) =>
                onDraft({
                  ...draft,
                  languages: draft.languages.map((x, k) =>
                    k === i ? { ...x, language: e.target.value } : x,
                  ),
                })
              }
            />
            <select
              aria-label={`Livello di ${l.language || `lingua ${i + 1}`} (QCER)`}
              className="h-9 rounded-md border bg-background px-2 text-sm"
              value={l.fluency ?? ""}
              onChange={(e) =>
                onDraft({
                  ...draft,
                  languages: draft.languages.map((x, k) =>
                    k === i
                      ? { ...x, fluency: e.target.value || undefined }
                      : x,
                  ),
                })
              }
            >
              <option value="">Livello non indicato</option>
              {QCER.map((q) => (
                <option key={q} value={q}>
                  {q === "Madrelingua" ? q : `${q} (QCER)`}
                </option>
              ))}
            </select>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Togli la lingua"
              onClick={() =>
                onDraft({
                  ...draft,
                  languages: draft.languages.filter((_, k) => k !== i),
                })
              }
            >
              <Trash2 className="size-4" />
            </Button>
          </div>
        ))}
        <Button
          variant="outline"
          size="sm"
          className="self-start"
          onClick={() =>
            onDraft({ ...draft, languages: [...draft.languages, {}] })
          }
        >
          <Plus className="size-4" /> Aggiungi una lingua
        </Button>
      </div>
    )
  if (EXTRA_SECTIONS.includes(section)) {
    const items = settings.extra?.[section] ?? []
    const [titleHint, textHint] = EXTRA_HELP[section] ?? ["Titolo", "Testo"]
    const set = (next: ExtraItem[]) =>
      onSettings({ ...settings, extra: { ...settings.extra, [section]: next } })
    return (
      <div className="flex flex-col gap-3">
        {items.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Sezione vuota: non compare nel CV finché non scrivi qualcosa.
          </p>
        )}
        {items.map((it, i) => (
          <div key={i} className="flex flex-col gap-1 rounded-md border p-2">
            <Input
              aria-label={`${SECTION_LABEL[section]}: ${titleHint} ${i + 1}`}
              placeholder={titleHint}
              value={it.title}
              onChange={(e) =>
                set(
                  items.map((x, k) =>
                    k === i ? { ...x, title: e.target.value } : x,
                  ),
                )
              }
            />
            <textarea
              aria-label={`${SECTION_LABEL[section]}: ${textHint} ${i + 1}`}
              placeholder={textHint}
              className="min-h-16 rounded-md border bg-background p-2 text-sm"
              value={it.text}
              onChange={(e) =>
                set(
                  items.map((x, k) =>
                    k === i ? { ...x, text: e.target.value } : x,
                  ),
                )
              }
            />
            <Button
              variant="ghost"
              size="sm"
              className="self-end"
              onClick={() => set(items.filter((_, k) => k !== i))}
            >
              <Trash2 className="size-4" /> Togli
            </Button>
          </div>
        ))}
        <Button
          variant="outline"
          size="sm"
          className="self-start"
          onClick={() => set([...items, { title: "", text: "" }])}
        >
          <Plus className="size-4" /> Aggiungi
        </Button>
      </div>
    )
  }
  return (
    <p className="text-sm text-muted-foreground">
      {SECTION_LABEL[section] ?? section}: questi dati vengono dal{" "}
      <Link to="/profilo" className="underline">
        Profilo
      </Link>{" "}
      e li modifichi lì; qui scegli solo se mostrarli e dove.
    </p>
  )
}
