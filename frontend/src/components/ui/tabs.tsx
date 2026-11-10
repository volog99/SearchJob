// Linguette (spec 2026-11-10 §3): «segmented» (sfondo) e «underline» (riga ambra che scorre sotto la voce attiva).
import * as TabsPrimitive from "@radix-ui/react-tabs"
import * as React from "react"

import { cn } from "@/lib/utils"

type TabsVariant = "segmented" | "underline"

const VariantContext = React.createContext<TabsVariant>("segmented")

function Tabs({
  className,
  variant = "segmented",
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Root> & { variant?: TabsVariant }) {
  return (
    <VariantContext.Provider value={variant}>
      <TabsPrimitive.Root
        data-slot="tabs"
        data-variant={variant}
        className={cn("flex flex-col gap-2", className)}
        {...props}
      />
    </VariantContext.Provider>
  )
}

/** Posiziona la riga sotto la voce attiva; si aggiorna quando cambia `data-state` o la misura. */
function useUnderline(enabled: boolean) {
  const ref = React.useRef<HTMLDivElement>(null)
  const [style, setStyle] = React.useState<React.CSSProperties>()
  React.useLayoutEffect(() => {
    const list = ref.current
    if (!enabled || !list) return
    const move = () => {
      const active = list.querySelector<HTMLElement>('[data-state="active"]')
      if (!active) return
      setStyle({
        transform: `translateX(${active.offsetLeft}px) scaleX(${active.offsetWidth})`,
      })
    }
    move()
    const observer = new MutationObserver(move)
    observer.observe(list, {
      subtree: true,
      attributes: true,
      attributeFilter: ["data-state"],
    })
    const resize =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(move)
    resize?.observe(list)
    return () => {
      observer.disconnect()
      resize?.disconnect()
    }
  }, [enabled])
  return { ref, style }
}

function TabsList({
  className,
  children,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.List>) {
  const underline = React.useContext(VariantContext) === "underline"
  const { ref, style } = useUnderline(underline)
  return (
    <TabsPrimitive.List
      ref={ref}
      data-slot="tabs-list"
      className={cn(
        underline
          ? "relative inline-flex h-10 w-fit max-w-full items-stretch overflow-x-auto border-b border-row-divider touch:h-11"
          : "bg-muted text-muted-foreground inline-flex h-9 w-fit items-center justify-center rounded-lg p-[3px] touch:h-11",
        className,
      )}
      {...props}
    >
      {children}
      {underline && (
        <span
          aria-hidden="true"
          data-slot="tabs-underline"
          className="absolute bottom-0 left-0 h-0.5 w-px origin-left bg-primary transition-transform duration-200 ease-out"
          style={style}
        />
      )}
    </TabsPrimitive.List>
  )
}

function TabsTrigger({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Trigger>) {
  const underline = React.useContext(VariantContext) === "underline"
  return (
    <TabsPrimitive.Trigger
      data-slot="tabs-trigger"
      className={cn(
        "focus-visible:ring-ring/50 text-muted-foreground inline-flex items-center justify-center gap-1.5 text-sm font-medium whitespace-nowrap transition-[color,box-shadow] outline-none focus-visible:ring-2 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
        underline
          ? "data-[state=active]:text-foreground hover:text-foreground h-full px-3 rounded-t-md"
          : "data-[state=active]:bg-surface-3 data-[state=active]:text-foreground h-[calc(100%-1px)] flex-1 rounded-md border border-transparent px-2 py-1",
        className,
      )}
      {...props}
    />
  )
}

function TabsContent({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Content>) {
  return (
    <TabsPrimitive.Content
      data-slot="tabs-content"
      className={cn("flex-1 outline-none", className)}
      {...props}
    />
  )
}

export { Tabs, TabsList, TabsTrigger, TabsContent }
