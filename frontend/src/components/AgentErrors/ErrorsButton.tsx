import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { TriangleAlert } from "lucide-react"

import { AgentErrorsService } from "@/client"
import { Button } from "@/components/ui/button"
import { K } from "@/lib/queryKeys"

/** Icona «Errori» nell'intestazione: il pallino rosso conta gli errori aperti Gravi o Critici. */
export default function ErrorsButton() {
  const badge = useQuery({
    queryKey: [K.agentErrors, "badge"],
    queryFn: () => AgentErrorsService.agentErrorsBadge().then((r) => r.data),
    refetchInterval: 60000,
  })
  const count = badge.data?.open_serious ?? 0
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label="Errori"
      className="relative"
      asChild
    >
      <Link to="/errori">
        <TriangleAlert className="size-5" />
        {count > 0 && (
          <span
            className="absolute -right-0.5 -top-0.5 rounded-full bg-destructive px-1 text-xs text-background"
            data-testid="errori-aperti"
          >
            {count}
          </span>
        )}
      </Link>
    </Button>
  )
}
