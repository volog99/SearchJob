"use client"

import {
  CircleCheckIcon,
  InfoIcon,
  Loader2Icon,
  OctagonXIcon,
  TriangleAlertIcon,
} from "lucide-react"
import { useIsMobile } from "@/hooks/useMobile"
import { Toaster as Sonner, type ToasterProps } from "sonner"

// La X degli avvisi è da 20px (stile di sonner, fuori dai layer): sul telefono va a 40px con `!`.
export const toastOptions = {
  // avviso neutro come nel prototipo (`.toast`): il tono lo dà solo l'icona, mai lo sfondo
  classNames: {
    closeButton: "touch:size-10!",
    actionButton: "h-8! px-3! touch:h-10!", // «Annulla» da 32 px (sonner lo fa da 24: al limite di WCAG 2.2)
    success: "[&_[data-icon]]:text-success",
    error: "[&_[data-icon]]:text-destructive",
    warning: "[&_[data-icon]]:text-warning",
    info: "[&_[data-icon]]:text-info",
  },
} satisfies ToasterProps["toastOptions"]

const Toaster = ({ ...props }: ToasterProps) => {
  // solo tema scuro; in basso al centro, sul telefono in alto (sotto il pollice che scrive)
  const mobile = useIsMobile()

  return (
    <Sonner
      theme="dark"
      position={mobile ? "top-center" : "bottom-center"}
      offset={{ bottom: 36 }} // sopra la barra di stato (prototipo `.toasts`)
      className="toaster group"
      toastOptions={toastOptions}
      icons={{
        success: <CircleCheckIcon className="size-4" />,
        info: <InfoIcon className="size-4" />,
        warning: <TriangleAlertIcon className="size-4" />,
        error: <OctagonXIcon className="size-4" />,
        loading: <Loader2Icon className="size-4 animate-spin" />,
      }}
      style={
        {
          "--normal-bg": "var(--popover)",
          "--normal-text": "var(--popover-foreground)",
          "--normal-border": "var(--border)",
          "--border-radius": "var(--radius)",
        } as React.CSSProperties
      }
      {...props}
    />
  )
}

export { Toaster }
