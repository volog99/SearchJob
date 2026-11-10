import { createFileRoute, redirect } from "@tanstack/react-router"

// La pagina Connettori è diventata la scheda «Usa» di Collegamenti (spec Fase 10 §10.3).
export const Route = createFileRoute("/_layout/connettori")({
  beforeLoad: () => {
    throw redirect({ to: "/collegamenti", search: { tab: "usa" } })
  },
})
