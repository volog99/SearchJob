import { createFileRoute, Outlet } from "@tanstack/react-router"

import PageHeader from "@/components/Common/PageHeader"
import { PageLoading } from "@/components/Common/PageState"
import SectionMenu from "@/components/Settings/SectionMenu"
import SettingsSearch from "@/components/Settings/SettingsSearch"
import { SaveStatus } from "@/components/Settings/SettingsUi"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/settings")({
  component: SettingsLayout,
  head: () => ({
    meta: [
      {
        title: "Impostazioni - SearchJob",
      },
    ],
  }),
})

function SettingsLayout() {
  const { user } = useAuth()
  if (!user) return <PageLoading />
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title="Impostazioni"
        subtitle="Si salvano da sole: cambia un valore e basta."
        actions={<SaveStatus />}
      />
      <SettingsSearch />
      <div className="flex gap-8">
        <SectionMenu className="hidden w-56 shrink-0 md:block" />
        <div className="flex min-w-0 max-w-[980px] flex-1 flex-col gap-4">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
