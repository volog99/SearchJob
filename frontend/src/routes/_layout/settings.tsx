import { createFileRoute, Outlet } from "@tanstack/react-router"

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
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight">Impostazioni</h1>
        <SaveStatus />
      </div>
      <SettingsSearch />
      <div className="flex gap-8">
        <SectionMenu className="hidden w-56 shrink-0 md:block" />
        <div className="min-w-0 flex-1">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
