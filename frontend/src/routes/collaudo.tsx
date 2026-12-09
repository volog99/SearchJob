// Pagina del collaudo (spec 2026-12-05-finestra-collaudo): finestra a sé, senza barra laterale, solo per l'amministratore.
import { createFileRoute, redirect } from "@tanstack/react-router"

import { UsersService } from "@/client"
import CollaudoWindow from "@/components/Collaudo/CollaudoWindow"
import "@/components/Collaudo/tema.css"
import "@/components/Collaudo/missioni.css"
import { autoLogin, isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/collaudo")({
  component: CollaudoWindow,
  beforeLoad: async () => {
    if (!isLoggedIn() && !(await autoLogin())) throw redirect({ to: "/login" })
    const { data: user } = await UsersService.readUserMe()
    if (!user.is_superuser) throw redirect({ to: "/" })
  },
  head: () => ({ meta: [{ title: "Collaudo - SearchJob" }] }),
})
