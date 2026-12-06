import {
  createFileRoute,
  Link,
  notFound,
  redirect,
  useLocation,
} from "@tanstack/react-router"
import { useEffect } from "react"

import SettingsSection from "@/components/Settings/SettingsSections"
import { focusField } from "@/components/Settings/SettingsUi"
import {
  type SectionId,
  sectionOf,
} from "@/components/Settings/settingsSectionList"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/settings/$section")({
  component: SettingsSectionPage,
  validateSearch: (search: Record<string, unknown>): { servizio?: string } =>
    typeof search.servizio === "string" && search.servizio
      ? { servizio: search.servizio }
      : {},
  beforeLoad: ({ params, search }) => {
    // Vecchio indirizzo «chiavi» (anche nei link del backend): le chiavi AI sono in «Intelligenza artificiale»;
    // quelle delle fonti (con `?servizio=`) restano in «Manutenzione e aggiornamenti», dove si aggiungono.
    if (params.section === "chiavi")
      throw redirect({
        to: "/settings/$section",
        params: { section: search.servizio ? "sistema" : "ai" },
        search,
        replace: true,
      })
    // Vecchia sezione «Connettori e plugin»: ora si gestiscono in Collegamenti (e la voce è in Avanzate).
    if (params.section === "connettori")
      throw redirect({ to: "/collegamenti", replace: true })
    if (!sectionOf(params.section as SectionId)) throw notFound()
  },
})

function SettingsSectionPage() {
  const { section } = Route.useParams()
  const { servizio } = Route.useSearch()
  const { hash } = useLocation()
  const { user } = useAuth()
  // Dalla ricerca: il campo può comparire dopo il caricamento dei dati, si riprova per poco.
  useEffect(() => {
    if (!hash) return
    let tries = 0
    const timer = window.setInterval(() => {
      if (focusField(hash) || ++tries > 20) window.clearInterval(timer)
    }, 100)
    return () => window.clearInterval(timer)
  }, [hash])
  return (
    <div className="flex flex-col gap-4">
      <Link to="/settings" className="text-sm underline md:hidden touch:py-2.5">
        ‹ Impostazioni
      </Link>
      <SettingsSection
        key={section}
        id={section as SectionId}
        admin={Boolean(user?.is_superuser)}
        service={servizio}
      />
    </div>
  )
}
