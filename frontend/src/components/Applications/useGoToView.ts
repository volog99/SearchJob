// Cambio di vista delle Candidature: Elenco e Bacheca restano su /candidature (?vista=), Risultati e Offerte
// tengono il loro indirizzo (/risultati, /offerte) così i collegamenti già in giro continuano a funzionare.
import { useNavigate } from "@tanstack/react-router"

import type { ApplicationsView } from "./ApplicationsPage"

export default function useGoToView() {
  const navigate = useNavigate()
  return (view: ApplicationsView) => {
    if (view === "risultati") return navigate({ to: "/statistiche" })
    if (view === "offerte") return navigate({ to: "/offerte", search: {} })
    return navigate({
      to: "/candidature",
      search: { vista: view === "bacheca" ? "bacheca" : undefined },
    })
  }
}
