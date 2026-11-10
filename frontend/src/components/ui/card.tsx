// Schede (spec 2026-11-10 §3): superficie 1 + bordo sottile, raggio 10 px, 20 px interni, titolo h2 e azione sulla stessa riga.
import type * as React from "react"

import { cn } from "@/lib/utils"

type CardProps = Omit<React.ComponentProps<"div">, "title"> & {
  /** Titolo h2 della scheda; con `action` stanno sulla stessa riga e il contenuto va subito sotto. */
  title?: React.ReactNode
  action?: React.ReactNode
}

function Card({ className, title, action, children, ...props }: CardProps) {
  return (
    <div
      data-slot="card"
      className={cn(
        "bg-card text-card-foreground flex flex-col gap-3 rounded-lg border py-5",
        className,
      )}
      {...props}
    >
      {title != null && (
        <div
          data-slot="card-header"
          className="flex items-center justify-between gap-3 px-5"
        >
          <h2 className="min-w-0 text-[17px] leading-6 font-semibold">
            {title}
          </h2>
          {action}
        </div>
      )}
      {children}
    </div>
  )
}

function CardHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-header"
      className={cn(
        "@container/card-header grid auto-rows-min grid-rows-[auto_auto] items-start gap-1.5 px-5 has-data-[slot=card-action]:grid-cols-[1fr_auto] [.border-b]:pb-5",
        className,
      )}
      {...props}
    />
  )
}

function CardTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-title"
      className={cn("text-[17px] leading-6 font-semibold", className)}
      {...props}
    />
  )
}

function CardDescription({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-description"
      className={cn("text-muted-foreground text-[13px] leading-[18px]", className)}
      {...props}
    />
  )
}

function CardAction({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-action"
      className={cn(
        "col-start-2 row-span-2 row-start-1 self-start justify-self-end",
        className,
      )}
      {...props}
    />
  )
}

function CardContent({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div data-slot="card-content" className={cn("px-5", className)} {...props} />
  )
}

function CardFooter({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-footer"
      className={cn("flex items-center px-5 [.border-t]:pt-5", className)}
      {...props}
    />
  )
}

export {
  Card,
  CardHeader,
  CardFooter,
  CardTitle,
  CardAction,
  CardDescription,
  CardContent,
}
