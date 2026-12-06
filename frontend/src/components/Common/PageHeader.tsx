// Testata di pagina (prototipo `.ph`): titolo 26/32 a 600, sottotitolo in --tx2, azioni a destra, linguette sotto.
import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

export default function PageHeader({
  title,
  subtitle,
  actions,
  tabs,
  className,
}: {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  tabs?: ReactNode
  className?: string
}) {
  return (
    <header
      data-slot="page-header"
      className={cn("mb-6 flex flex-col gap-4", className)}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-[26px] leading-8 font-semibold tracking-[-0.022em] text-balance">
            {title}
          </h1>
          {subtitle && (
            <p className="text-foreground-secondary mt-1 text-sm">{subtitle}</p>
          )}
        </div>
        {actions && (
          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
            {actions}
          </div>
        )}
      </div>
      {tabs}
    </header>
  )
}
