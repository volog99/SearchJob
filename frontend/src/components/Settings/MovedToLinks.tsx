// Email, connettori e plugin si gestiscono in un posto solo: la pagina Collegamenti (spec Fase 10 §10.3).
import { Link } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"

export default function MovedToLinks({ what }: { what: string }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-4 text-sm">
      <span>
        {what} si collegano e si verificano nella pagina <b>Collegamenti</b>.
      </span>
      <Button asChild variant="outline">
        <Link to="/collegamenti">Apri Collegamenti</Link>
      </Button>
    </div>
  )
}
