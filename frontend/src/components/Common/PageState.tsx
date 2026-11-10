// Stati comuni delle pagine: caricamento, profilo mancante, errore con «Riprova» (mai una pagina bianca).
import { Link } from "@tanstack/react-router"
import { AxiosError } from "axios"
import { AlertTriangle } from "lucide-react"
import { useState } from "react"

import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"

/** La causa in italiano (spec 2026-11-10 §4): stato HTTP, rete assente o il messaggio dell'errore. */
export function errorCause(error: unknown): string {
  if (error instanceof AxiosError) {
    const status = error.response?.status
    if (status) return `Il server ha risposto con un errore (${status}).`
    return "Il server non ha risposto: controlla che sia acceso."
  }
  if (error instanceof Error && error.message) return error.message
  return "Qualcosa è andato storto."
}

type PageErrorProps = {
  /** Cosa non si è caricato: «gli annunci», «lo stato della cassaforte» */
  what?: string
  title?: string
  error?: unknown
  onRetry?: () => void
  className?: string
}

/** Riquadro inline con causa, «Riprova» e «Dettagli» (solo con i dettagli tecnici accesi). */
export function PageError({
  what,
  title,
  error,
  onRetry,
  className,
}: PageErrorProps) {
  const [details, setDetails] = useState(false)
  const technical =
    error instanceof Error ? `${error.name}: ${error.message}` : String(error)
  return (
    <div
      role="alert"
      data-testid="errore-pagina"
      className={cn(
        "bg-destructive-soft border-destructive flex flex-col gap-3 rounded-[10px] border-l-[3px] p-4 animate-fade-in",
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle
          className="text-destructive mt-0.5 size-4 shrink-0"
          aria-hidden="true"
        />
        <div className="flex min-w-0 flex-col gap-1">
          <h2 className="text-[15px] font-semibold">
            {title ?? `Non riesco a caricare ${what ?? "la pagina"}`}
          </h2>
          <p className="text-foreground-secondary text-sm">
            {errorCause(error)}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 pl-7">
        {onRetry && (
          <Button size="sm" variant="outline" onClick={onRetry}>
            Riprova
          </Button>
        )}
        {error != null && (
          <Technical>
            <Button
              size="sm"
              variant="ghost"
              aria-expanded={details}
              onClick={() => setDetails((d) => !d)}
            >
              Dettagli
            </Button>
          </Technical>
        )}
      </div>
      {details && (
        <pre className="text-muted-foreground overflow-x-auto pl-7 font-mono text-xs whitespace-pre-wrap">
          {technical}
        </pre>
      )}
    </div>
  )
}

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
