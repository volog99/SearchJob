// Testo dell'informativa privacy in fondo al primo contatto di «Da solo» (spec dell'invio §6.4). Si salva uscendo
// dal campo; vuoto = testo di serie.
import { useEffect, useState } from "react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { useSaveState } from "./useAppSettings"

/** Copia di `privacy_note.LINE` del backend (un test le confronta). */
export const DEFAULT_PRIVACY_NOTE =
  "Trattamento dei dati: CV inviato di mia iniziativa; il consenso non è necessario (art. 111-bis del Codice privacy) e l'informativa dell'art. 13 GDPR va fornita al primo contatto utile."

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
  const state = useSaveState()
  const [sent, setSent] = useState(false)
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor="informativa" className="text-sm font-medium">
        Informativa privacy nelle email
      </label>
      <p className="text-xs text-muted-foreground">
        Va in fondo alla prima email di «Da solo» a un indirizzo. Vuoto = testo
        di serie.
      </p>
      {!text.trim() && (
        <>
          <p className="rounded-md border border-dashed p-2 text-xs">
            {DEFAULT_PRIVACY_NOTE}
          </p>
          <Alert variant="warning">
            <AlertDescription>
              Il testo di serie non è ancora verificato sul testo di legge:
              leggilo prima di accendere «Da solo», o scrivi il tuo.
            </AlertDescription>
          </Alert>
        </>
      )}
      <textarea
        id="informativa"
        rows={3}
        maxLength={600}
        className="w-full rounded-md border bg-background px-2 py-1 text-sm"
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => {
          if (text.trim() !== value.trim()) {
            save({ privacy_note: text.trim() || null })
            setSent(true)
          }
        }}
      />
      {sent && state.kind === "saved" && (
        <span role="status" className="text-xs text-muted-foreground">
          Salvato
        </span>
      )}
    </div>
  )
}
