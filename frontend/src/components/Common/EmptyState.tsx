// Stato vuoto comune (spec Fase 10 §10.5, grafica 2026-11-10 §3): icona, un messaggio e, se serve, l'azione che lo risolve.
import type { ReactNode } from "react"

import {
  Empty,
  EmptyDescription,
  EmptyIcon,
  EmptyTitle,
} from "@/components/ui/empty"

export default function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string
  description?: string
  action?: ReactNode
  icon?: ReactNode
}) {
  return (
    <Empty data-testid="vuoto">
      {icon && <EmptyIcon>{icon}</EmptyIcon>}
      <EmptyTitle>{title}</EmptyTitle>
      {description && <EmptyDescription>{description}</EmptyDescription>}
      {action && <div className="mt-2">{action}</div>}
    </Empty>
  )
}
