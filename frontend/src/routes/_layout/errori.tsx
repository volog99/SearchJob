// La pagina Errori è una linguetta di /admin: il vecchio indirizzo (anche quello delle notifiche, con `azione`)
// porta lì.
import { createFileRoute, redirect } from "@tanstack/react-router"

export const Route = createFileRoute("/_layout/errori")({
  validateSearch: (s: Record<string, unknown>): { azione?: string } => ({
    azione: typeof s.azione === "string" ? s.azione : undefined,
  }),
  beforeLoad: ({ search }) => {
    throw redirect({
      to: "/admin",
      search: { tab: "errori", azione: search.azione },
      replace: true,
    })
  },
})
