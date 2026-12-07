import { createFileRoute, Outlet, useParams } from "@tanstack/react-router"

import { PageLoading } from "@/components/Common/PageState"
import SectionMenu from "@/components/Settings/SectionMenu"
import SettingsSearch from "@/components/Settings/SettingsSearch"
import { SaveStatus } from "@/components/Settings/SettingsUi"
import { sectionOf } from "@/components/Settings/settingsSectionList"
import useAuth from "@/hooks/useAuth"
import { useBreadcrumbs } from "@/lib/breadcrumbs"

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
  const { section } = useParams({ strict: false }) as { section?: string }
  const title = sectionOf(section ?? "generale")?.title
  useBreadcrumbs(
    title
      ? [{ label: "Impostazioni", to: "/settings" }, { label: title }]
      : [{ label: "Impostazioni" }],
  )
  if (!user) return <PageLoading />
  return (
    <div className="flex gap-8">
      <SectionMenu className="hidden w-60 shrink-0 self-start md:block" />
      <div className="flex min-w-0 max-w-[980px] flex-1 flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SettingsSearch />
          <SaveStatus />
        </div>
        <Outlet />
      </div>
    </div>
  )
}
