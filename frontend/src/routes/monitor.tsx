// Pagina del monitor (spec 2026-12-05-monitor): finestra a sé, senza barra laterale, solo per l'amministratore.
import { createFileRoute, redirect } from "@tanstack/react-router"

import { UsersService } from "@/client"
import MonitorWindow from "@/components/Monitor/MonitorWindow"
import { autoLogin, isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/monitor")({
  component: MonitorWindow,
  beforeLoad: async () => {
    if (!isLoggedIn() && !(await autoLogin())) throw redirect({ to: "/login" })
    const { data: user } = await UsersService.readUserMe()
    if (!user.is_superuser) throw redirect({ to: "/" })
  },
  head: () => ({ meta: [{ title: "Monitor - SearchJob" }] }),
})
