// Avvisi dell'app. Nella finestra del monitor (420 px, avvisi in alto) coprivano titolo, «Pausa» e filtri
// (prova reale del 05/12/2026); lì lo stato del server lo dice già la finestra, quindi non si mostrano.
import { type AnyRouter, useRouterState } from "@tanstack/react-router"

import { Toaster } from "@/components/ui/sonner"

export default function AppToaster({ router }: { router: AnyRouter }) {
  const monitor = useRouterState({
    router,
    select: (s) => s.location.pathname === "/monitor",
  })
  return monitor ? null : <Toaster richColors closeButton />
}
