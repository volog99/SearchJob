// Stato vuoto comune (spec Fase 10 §10.5): un messaggio e, se serve, l'azione che lo risolve.
import type { ReactNode } from "react"

import { Empty, EmptyDescription, EmptyTitle } from "@/components/ui/empty"

export default function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description?: string
  action?: ReactNode
}) {
  return (
    <Empty data-testid="vuoto">
      <EmptyTitle>{title}</EmptyTitle>
      {description && <EmptyDescription>{description}</EmptyDescription>}
      {action}
    </Empty>
  )
}
