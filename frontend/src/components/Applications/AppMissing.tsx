// La candidatura dell'indirizzo non c'è più (eliminata, o di un altro profilo): si dice e si torna all'elenco.
import { Link } from "@tanstack/react-router"

import EmptyState from "@/components/Common/EmptyState"
import { Button } from "@/components/ui/button"

export default function AppMissing({ what }: { what: string }) {
  return (
    <EmptyState
      title={`${what} non si trova più.`}
      description="La candidatura può essere stata eliminata, o appartiene a un altro profilo."
      action={
        <Button asChild>
          <Link to="/candidature" search={{}}>
            Torna alle Candidature
          </Link>
        </Button>
      }
    />
  )
}
