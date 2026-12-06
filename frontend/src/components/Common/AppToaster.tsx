// Avvisi dell'app. Nella finestra del monitor (420 px, avvisi in alto) coprivano titolo, «Pausa» e filtri
// (prova reale del 05/12/2026); lì lo stato del server lo dice già la finestra, quindi non si mostrano.
// Lo stesso vale per la finestra del collaudo, che mostra gli errori nel punto in cui nascono.
import { type AnyRouter, useRouterState } from "@tanstack/react-router"

import { Toaster } from "@/components/ui/sonner"

const WINDOWS = ["/monitor", "/collaudo"]

export default function AppToaster({ router }: { router: AnyRouter }) {
  const aside = useRouterState({
    router,
    select: (s) => WINDOWS.includes(s.location.pathname),
  })
  return aside ? null : <Toaster richColors closeButton />
}
