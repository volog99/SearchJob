// «Inserisci i dati a mano» per un documento illeggibile: si sceglie cosa contiene e si apre il modulo
// giusto nella scheda (`/profilo?modifica=<sezione>`, spec 2026-11-10 §1).
import { useNavigate } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"
import SheetDialog from "./SheetDialog"
import { MANUAL_CHOICES } from "./sheetFields"

export default function ManualEntryChooser({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const navigate = useNavigate()
  return (
    <SheetDialog
      open={open}
      onClose={onClose}
      title="Cosa contiene questo documento?"
      description="Scegli e scrivi i dati: li salvi tu, l'AI non aggiunge nulla."
    >
      <div className="grid grid-cols-2 gap-2">
        {MANUAL_CHOICES.map((c) => (
          <Button
            key={c.key}
            variant="outline"
            onClick={() => {
              onClose()
              navigate({ to: "/profilo", search: { modifica: c.key } })
            }}
          >
            {c.label}
          </Button>
        ))}
      </div>
    </SheetDialog>
  )
}
