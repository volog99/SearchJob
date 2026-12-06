// Testata di pagina (prototipo `.ph`): titolo 26/32 a 600, sottotitolo in --tx2, azioni a destra, linguette sotto.
import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

export default function PageHeader({
  title,
  subtitle,
  actions,
  tabs,
  className,
  compact,
}: {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  tabs?: ReactNode
  className?: string
  /** Molte azioni: il sottotitolo si accorcia (con «…») invece di mandarle a capo sotto il titolo. */
  compact?: boolean
}) {
  return (
    <header
      data-slot="page-header"
      className={cn("mb-6 flex flex-col gap-4", className)}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className={cn("min-w-0", compact && "min-w-48 flex-1 basis-0")}>
          <h1 className="text-[26px] leading-8 font-semibold tracking-[-0.022em] text-balance">
            {title}
          </h1>
          {subtitle && (
            <p
              className={cn(
                "text-foreground-secondary mt-1 text-sm",
                compact && "truncate",
              )}
            >
              {subtitle}
            </p>
          )}
        </div>
        {actions && (
          <div
            className={cn(
              "flex min-w-0 max-w-full flex-wrap items-center gap-2",
              compact && "shrink-0",
            )}
          >
            {actions}
          </div>
        )}
      </div>
      {tabs}
    </header>
  )
}
