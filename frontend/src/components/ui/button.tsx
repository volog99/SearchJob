// Pulsanti (spec 2026-11-10 §3): primario, secondario, fantasma, distruttivo, link; 32/36/40 px; stato in attesa.
import { Slot as SlotPrimitive } from "radix-ui"
import { cva, type VariantProps } from "class-variance-authority"
import { Loader2 } from "lucide-react"
import * as React from "react"

import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[7px] text-sm font-medium transition-[color,background-color,border-color,box-shadow,transform] duration-150 ease-out active:scale-98 disabled:pointer-events-none disabled:border-[var(--line)] disabled:bg-card disabled:text-[var(--txd)] disabled:shadow-none[&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4 shrink-0 [&_svg]:shrink-0 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background aria-invalid:ring-destructive/40 aria-invalid:border-destructive",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-active",
        // contorno e testo rosso, come nel prototipo (`.b.d`): il riempimento solo al passaggio
        destructive:
          "border border-[var(--line2)] bg-transparent text-destructive hover:border-destructive hover:bg-destructive-soft focus-visible:ring-destructive",
        outline:
          "border border-[var(--line2)] bg-card text-foreground shadow-rim hover:border-border-strong hover:bg-surface-2",
        secondary:
          "border border-[var(--line2)] bg-secondary text-foreground shadow-rim hover:border-border-strong hover:bg-secondary-hover",
        ghost:
          "text-foreground-secondary hover:bg-surface-2 hover:text-foreground",
        link: "text-primary underline-offset-4 hover:underline",
      },
      // 32 px di serie, 28 piccolo, 36 grande (prototipo `.b`, `.b.xs`, `.b.lg`); sul telefono almeno 40
      size: {
        default: "h-8 px-3 has-[>svg]:px-2.5 touch:min-h-10",
        sm: "h-7 gap-1.5 px-2 text-[12px] has-[>svg]:px-2 touch:min-h-10",
        lg: "h-9 px-4 has-[>svg]:px-3 touch:min-h-10",
        icon: "size-8 touch:size-10",
        "icon-sm": "size-7 touch:size-10",
        "icon-lg": "size-9 touch:size-10",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
)

type ButtonProps = React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
    /** In attesa: spinner 14 px, testo al gerundio, `aria-busy`, larghezza bloccata. */
    pending?: boolean
    pendingLabel?: string
  }

function Button({
  className,
  variant,
  size,
  asChild = false,
  pending,
  pendingLabel,
  children,
  disabled,
  style,
  ...props
}: ButtonProps) {
  const Comp = asChild ? SlotPrimitive.Slot : "button"
  const ref = React.useRef<HTMLButtonElement>(null)
  // Larghezza misurata a ogni render «normale»: quando parte l'attesa il pulsante non si restringe.
  const widthRef = React.useRef<number | undefined>(undefined)
  const tracked = pending !== undefined
  React.useLayoutEffect(() => {
    if (tracked && !pending && ref.current)
      widthRef.current = ref.current.offsetWidth
  })
  const busy = Boolean(pending)
  const fixedStyle =
    busy && widthRef.current ? { ...style, minWidth: widthRef.current } : style

  return (
    <Comp
      ref={ref}
      data-slot="button"
      data-variant={variant ?? "default"} // un solo primario per vista: si conta dai test (G19)
      className={cn(buttonVariants({ variant, size, className }))}
      aria-busy={busy || undefined}
      disabled={busy || disabled}
      style={fixedStyle}
      {...props}
    >
      {busy && !asChild ? (
        <>
          <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
          {pendingLabel ?? children}
        </>
      ) : (
        children
      )}
    </Comp>
  )
}

export { Button, type ButtonProps, buttonVariants }
