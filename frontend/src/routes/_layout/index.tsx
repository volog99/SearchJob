import { createFileRoute } from "@tanstack/react-router"

import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/")({
  component: Profilo,
  head: () => ({
    meta: [
      {
        title: "Profilo - SearchJob",
      },
    ],
  }),
})

function Profilo() {
  const { user: currentUser } = useAuth()

  return (
    <div>
      <h1 className="text-2xl truncate max-w-sm">
        Ciao, {currentUser?.full_name || currentUser?.email}
      </h1>
      <p className="text-muted-foreground">
        Qui troverai il tuo profilo, i documenti e i CV.
      </p>
    </div>
  )
}
