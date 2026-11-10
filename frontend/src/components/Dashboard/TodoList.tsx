import { Link } from "@tanstack/react-router"
import { ArrowRight } from "lucide-react"

import type { TodoItem } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

/** Da fare oggi: ogni voce porta alla pagina giusta; vuoto → «Tutto in ordine». */
export default function TodoList({ items }: { items: TodoItem[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Da fare oggi</CardTitle>
      </CardHeader>
      <CardContent className="text-sm" data-testid="da-fare">
        {items.length === 0 ? (
          <p className="text-muted-foreground">Tutto in ordine.</p>
        ) : (
          <ul className="flex flex-col divide-y">
            {items.map((t) => (
              <li key={`${t.kind}-${t.link}-${t.text}`}>
                <Link
                  to={t.link.split("?")[0]}
                  search={Object.fromEntries(
                    new URLSearchParams(t.link.split("?")[1] ?? ""),
                  )}
                  className="group flex items-center gap-3 py-2 first:pt-0 last:pb-0 hover:text-primary"
                >
                  <span className="min-w-0 flex-1">{t.text}</span>
                  <ArrowRight
                    className="size-4 shrink-0 text-muted-foreground group-hover:text-primary"
                    aria-hidden="true"
                  />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
