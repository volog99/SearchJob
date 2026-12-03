// Badge e chip (spec 2026-11-10 §3): raggio 4 px, 22 px, tenue + testo colorato; tono AI con scintilla; conteggio in mono.
import { Slot as SlotPrimitive } from "radix-ui"
import { cva, type VariantProps } from "class-variance-authority"
import { Sparkles } from "lucide-react"
import type * as React from "react"

import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex h-[22px] items-center justify-center gap-1 rounded-sm border border-transparent px-1.5 text-xs font-medium w-fit whitespace-nowrap shrink-0 [&>svg]:size-3 [&>svg]:pointer-events-none focus-visible:ring-2 focus-visible:ring-ring/50 aria-invalid:ring-destructive/40 aria-invalid:border-destructive transition-[color,box-shadow] overflow-hidden",
  {
    variants: {
      variant: {
        default: "bg-primary-soft text-primary [a&]:hover:bg-primary/20",
        secondary:
          "bg-surface-3 text-foreground-secondary [a&]:hover:bg-surface-2",
        destructive:
          "bg-destructive-soft text-destructive [a&]:hover:bg-destructive/20 focus-visible:ring-destructive/40",
        outline:
          "border-border-strong text-foreground [a&]:hover:bg-surface-2",
        count:
          "bg-surface-3 text-foreground-secondary font-mono tabular-nums px-1.5",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
)

export type BadgeTone =
  | "neutral"
  | "info"
  | "primary"
  | "success"
  | "warning"
  | "destructive"
  | "ai"

const TONES: Record<BadgeTone, string> = {
  neutral: "bg-surface-3 text-foreground-secondary",
  info: "bg-info-soft text-info",
  primary: "bg-primary-soft text-primary",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  destructive: "bg-destructive-soft text-destructive",
  ai: "bg-ai-soft text-ai",
}

function Badge({
  className,
  variant,
  tone,
  asChild = false,
  children,
  ...props
}: React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { asChild?: boolean; tone?: BadgeTone }) {
  const Comp = asChild ? SlotPrimitive.Slot : "span"

  return (
    <Comp
      data-slot="badge"
      data-tone={tone}
      className={cn(badgeVariants({ variant }), tone && TONES[tone], className)}
      {...props}
    >
      {tone === "ai" && <Sparkles aria-hidden="true" />}
      {children}
    </Comp>
  )
}

export { Badge, badgeVariants }
