// Comandi sopra l'anteprima: modello, 1 o 2 pagine e foto (R6, F43). Il modello a due colonne è solo per la carta.
import FilePicker from "@/components/Common/FilePicker"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import type { Settings } from "./StudioEditor"
import { STYLES, type Style } from "./sheet"

export default function PreviewControls({
  style,
  onStyle,
  settings,
  onSettings,
  onPhoto,
}: {
  style: Style
  onStyle: (s: Style) => void
  settings: Settings
  onSettings: (s: Settings) => void
  onPhoto: (file: File) => void
}) {
  const pages = settings.pages ?? 2
  return (
    <div className="flex flex-col gap-2 text-sm">
      <div
        role="radiogroup"
        aria-label="Modello"
        className="flex flex-wrap gap-1"
      >
        {STYLES.map((s) => (
          // biome-ignore lint/a11y/useSemanticElements: pulsanti «radio» ARIA, come nel prototipo
          <button
            key={s.id}
            type="button"
            role="radio"
            aria-checked={style === s.id}
            title={s.hint}
            onClick={() => onStyle(s.id)}
            className={`min-h-9 rounded-md border px-2 ${style === s.id ? "border-primary bg-accent" : "bg-background"}`}
          >
            {s.label}
          </button>
        ))}
      </div>
      {style === "stampa" && (
        <p className="text-muted-foreground">
          Due colonne: bello su carta, ma i filtri online lo leggono male. Per
          inviare online scegli «ATS essenziale» o «Moderno».
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <div
          role="radiogroup"
          aria-label="Lunghezza"
          className="flex items-center gap-1"
        >
          {([1, 2] as const).map((n) => (
            // biome-ignore lint/a11y/useSemanticElements: pulsanti «radio» ARIA, come nel prototipo
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={pages === n}
              onClick={() => onSettings({ ...settings, pages: n })}
              className={`min-h-9 rounded-md border px-2 ${pages === n ? "border-primary bg-accent" : "bg-background"}`}
            >
              {n === 1 ? "1 pagina" : "2 pagine"}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <Switch
            id="cv-foto"
            checked={settings.photo}
            onCheckedChange={(photo) => onSettings({ ...settings, photo })}
          />
          <Label htmlFor="cv-foto" className="font-normal">
            Foto (meglio senza per i filtri online)
          </Label>
          {settings.photo && (
            <FilePicker
              label="Carica la foto"
              accept="image/*"
              onFile={onPhoto}
            />
          )}
        </div>
      </div>
    </div>
  )
}
