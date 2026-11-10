import { createFileRoute } from "@tanstack/react-router"

import SectionMenu from "@/components/Settings/SectionMenu"
import SettingsSection from "@/components/Settings/SettingsSections"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/settings/")({
  component: SettingsHome,
})

/** Su telefono l'elenco delle sezioni; su desktop direttamente «Generale». */
function SettingsHome() {
  const { user } = useAuth()
  return (
    <>
      <SectionMenu className="md:hidden" />
      <div className="hidden md:block">
        <SettingsSection id="generale" admin={Boolean(user?.is_superuser)} />
      </div>
    </>
  )
}
