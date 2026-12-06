// Riquadro di pagina con tinta per significato (spec ridisegno §2.2): ghiaccio = tempo e scadenze, salvia =
// valutazione, sabbia = ricerche e fonti, nessuna = grafite. La tinta viene dal titolo (`tintFor`, catalogo in
// `styles/tints.ts`) o dalla prop `tint`; mai sulle finestre né dentro. I colori derivati (--zt, --zt-head,
// --zt-title, --sh-tint) stanno in `styles/tokens.css`. Adattato da `.box.f-z` di docs/design/prototipo/.
import type { ReactNode } from "react"

import { cn } from "@/lib/utils"
import { type Tint, tintFor } from "@/styles/tints"

export default function Box({
  title,
  actions,
  tint,
  children,
  className,
  bodyClassName,
  id,
}: {
  title?: string
  actions?: ReactNode
  /** Tinta forzata: `none` = grafite anche se il titolo ne avrebbe una. */
  tint?: Tint | "none"
  children?: ReactNode
  className?: string
  bodyClassName?: string
  id?: string
}) {
  const resolved =
    tint === "none" ? "" : (tint ?? (title ? tintFor(title) : ""))
  const titleId = `${id ?? title}-titolo`
  return (
    <section
      id={id}
      data-slot="box"
      data-tint={resolved || undefined}
      aria-labelledby={title ? titleId : undefined}
      className={cn(
        resolved,
        "bg-card text-card-foreground overflow-hidden rounded-[10px] border",
        resolved
          ? "shadow-tint border-[var(--zb)] bg-[var(--zt)]"
          : "shadow-box border-border",
        className,
      )}
    >
      {title && (
        <div
          className={cn(
            "flex h-12 items-center gap-2 border-b px-4",
            resolved
              ? "border-[var(--zl)] bg-[var(--zt-head)]"
              : "border-[var(--line)]",
          )}
        >
          <h2
            id={titleId}
            className={cn(
              "min-w-0 text-[15px] leading-5 font-semibold",
              resolved && "text-[var(--zt-title)]",
            )}
          >
            {title}
          </h2>
          {actions && (
            <div className="ml-auto flex items-center gap-2">{actions}</div>
          )}
        </div>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  )
}
