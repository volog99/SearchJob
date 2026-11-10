// Pagina 404 (spec 2026-11-10 §4): icona, «Pagina non trovata», il passo successivo.
import { Link } from "@tanstack/react-router"
import { FileQuestion } from "lucide-react"

import EmptyState from "@/components/Common/EmptyState"
import { Button } from "@/components/ui/button"

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-2xl p-6" data-testid="not-found">
      <EmptyState
        icon={<FileQuestion className="size-5" aria-hidden="true" />}
        title="Pagina non trovata"
        description="L'indirizzo non corrisponde a nessuna pagina di SearchJob. Controlla il collegamento o riparti dal Pannello."
        action={
          <Button asChild>
            <Link to="/">Torna al Pannello</Link>
          </Button>
        }
      />
    </div>
  )
}
