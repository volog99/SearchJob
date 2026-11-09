// Stati comuni delle pagine: caricamento e profilo mancante (mai una pagina bianca).
import { Link } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"

export function PageLoading() {
  return (
    <div
      className="flex flex-col gap-4"
      aria-busy="true"
      data-testid="pagina-in-caricamento"
    >
      <span className="sr-only">Caricamento…</span>
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-4 w-80 max-w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  )
}

type NoProfileProps = {
  /** cosa offre la pagina una volta creato il profilo */
  what?: string
  /** la lista dei profili non si è potuta leggere */
  error?: boolean
  testId?: string
}

export function NoProfile({
  what,
  error = false,
  testId = "senza-profilo",
}: NoProfileProps) {
  return (
    <Card data-testid={testId}>
      <CardContent className="flex flex-col items-start gap-3 p-6">
        {error ? (
          <>
            <h2 className="text-lg font-semibold">
              Impossibile leggere i tuoi profili
            </h2>
            <p className="text-muted-foreground">
              Il server non ha risposto. Riprova tra poco ricaricando la pagina.
            </p>
          </>
        ) : (
          <>
            <h2 className="text-lg font-semibold">
              Crea il tuo profilo per iniziare
            </h2>
            {what && <p className="text-muted-foreground">{what}</p>}
            <Button asChild>
              <Link to="/profilo">Crea il profilo</Link>
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  )
}
