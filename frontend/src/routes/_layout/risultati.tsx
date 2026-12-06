// «Risultati» ora è «Statistiche» (spec ridisegno §3.4): il vecchio indirizzo rinvia, così i collegamenti già in
// giro continuano a funzionare.
import { createFileRoute, redirect } from "@tanstack/react-router"

export const Route = createFileRoute("/_layout/risultati")({
  beforeLoad: () => {
    throw redirect({ to: "/statistiche", replace: true })
  },
})
