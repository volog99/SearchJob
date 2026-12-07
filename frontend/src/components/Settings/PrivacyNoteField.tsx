// Testo dell'informativa privacy in fondo al primo contatto di «Da solo» (spec dell'invio §6.4). Si salva uscendo
// dal campo; vuoto = testo di serie.
import { useEffect, useState } from "react"

export function PrivacyNoteField({
  value,
  save,
  disabled,
}: {
  value: string
  save: (body: Record<string, unknown>) => void
  disabled: boolean
}) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor="informativa" className="text-sm font-medium">
        Informativa privacy nelle email
      </label>
      <p className="text-xs text-muted-foreground">
        Va in fondo alla prima email di «Da solo» a un indirizzo. Vuoto = testo
        di serie, ancora da confermare sul testo di legge.
      </p>
      <textarea
        id="informativa"
        rows={3}
        maxLength={600}
        className="w-full rounded-md border bg-background px-2 py-1 text-sm"
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => {
          if (text.trim() !== value.trim())
            save({ privacy_note: text.trim() || null })
        }}
      />
    </div>
  )
}
