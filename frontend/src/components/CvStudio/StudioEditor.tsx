// Colonna «Contenuto» dello studio: titolo, profilo, competenze in evidenza, ordine delle sezioni, punti delle
// esperienze e foto. Le modifiche restano in bozza finché non si salva (spec Fase 11 §D.1).
import { Plus, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import SectionOrder from "./SectionOrder"

export type Work = Record<string, unknown> & {
  name?: string
  position?: string
  highlights?: string[]
}
export type Draft = {
  basics: Record<string, unknown> & { label?: string; summary?: string }
  work: Work[]
}
export type Settings = {
  order: string[]
  hidden: string[]
  highlight: string[]
  photo: boolean
  photo_document_id?: string | null
}

const MAX_HIGHLIGHT = 12

export default function StudioEditor({
  draft,
  settings,
  onDraft,
  onSettings,
  onPhoto,
}: {
  draft: Draft
  settings: Settings
  onDraft: (d: Draft) => void
  onSettings: (s: Settings) => void
  onPhoto: (file: File) => void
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
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <Label htmlFor="cv-titolo">Titolo</Label>
        <Input
          id="cv-titolo"
          value={draft.basics.label ?? ""}
          placeholder="Es. Carrellista e magazziniere"
          onChange={(e) => setBasics("label", e.target.value)}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="cv-profilo">Profilo</Label>
        <textarea
          id="cv-profilo"
          className="min-h-24 rounded-md border bg-background p-2 text-sm"
          value={draft.basics.summary ?? ""}
          onChange={(e) => setBasics("summary", e.target.value)}
        />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="cv-competenze">
          Competenze in evidenza (con virgole, al massimo {MAX_HIGHLIGHT})
        </Label>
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
      </div>
      <div className="flex flex-col gap-1">
        <span className="text-sm font-medium">
          Ordine delle sezioni (trascina)
        </span>
        <SectionOrder
          order={settings.order}
          hidden={settings.hidden}
          onChange={(order, hidden) =>
            onSettings({ ...settings, order, hidden })
          }
        />
      </div>
      {draft.work.map((w, i) => (
        <fieldset key={`${w.name}-${i}`} className="flex flex-col gap-1">
          <legend className="text-sm font-medium">
            Esperienza:{" "}
            {[w.position, w.name].filter(Boolean).join(" — ") || "senza nome"}
          </legend>
          {(w.highlights ?? []).map((h, j) => (
            <div key={j} className="flex gap-1">
              <Input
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
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Switch
          id="cv-foto"
          checked={settings.photo}
          onCheckedChange={(photo) => onSettings({ ...settings, photo })}
        />
        <Label htmlFor="cv-foto" className="font-normal">
          Foto nel CV (meglio senza per i filtri online; «ATS essenziale» non la
          usa mai)
        </Label>
        {settings.photo && (
          <Input
            type="file"
            accept="image/*"
            aria-label="Carica la foto"
            className="max-w-64"
            onChange={(e) => e.target.files?.[0] && onPhoto(e.target.files[0])}
          />
        )}
      </div>
    </div>
  )
}
