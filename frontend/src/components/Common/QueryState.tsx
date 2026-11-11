// Stati condivisi di una lettura (piano M7): scheletro, errore con «Riprova», vuoto, contenuto.
import type { ReactNode } from "react"

import EmptyState from "@/components/Common/EmptyState"
import { PageError } from "@/components/Common/PageState"
import { Skeleton } from "@/components/ui/skeleton"

export default function QueryState({
  what,
  loading = false,
  error,
  onRetry,
  empty = false,
  emptyTitle = "Niente da mostrare",
  emptyDescription,
  emptyAction,
  emptyIcon,
  rows = 3,
  children,
}: {
  what: string // «gli utenti», «i contatti»: completa «Non riesco a caricare …»
  loading?: boolean
  error?: unknown
  onRetry: () => void
  empty?: boolean
  emptyTitle?: string
  emptyDescription?: string
  emptyAction?: ReactNode
  emptyIcon?: ReactNode
  rows?: number
  children: ReactNode
}) {
  if (error) return <PageError what={what} error={error} onRetry={onRetry} />
  if (loading)
    return (
      <div
        data-testid="in-caricamento"
        aria-busy="true"
        className="flex flex-col gap-2"
      >
        {Array.from({ length: rows }, (_, i) => (
          <Skeleton key={String(i)} className="h-11 w-full" />
        ))}
      </div>
    )
  if (empty)
    return (
      <EmptyState
        title={emptyTitle}
        description={emptyDescription}
        action={emptyAction}
        icon={emptyIcon}
      />
    )
  return <>{children}</>
}
