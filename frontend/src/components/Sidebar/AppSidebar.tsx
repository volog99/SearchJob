import { useQuery } from "@tanstack/react-query"
import {
  Briefcase,
  Building2,
  CalendarCheck,
  ChartColumn,
  ClipboardList,
  Contact,
  LayoutDashboard,
  Plug,
  Settings,
  SlidersHorizontal,
  TriangleAlert,
  UserRound,
  Users,
} from "lucide-react"
import { ObligationsService } from "@/client"
import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import { type Item, Main } from "./Main"
import { User } from "./User"

const baseItems: Item[] = [
  { icon: LayoutDashboard, title: "Dashboard", path: "/" },
  { icon: UserRound, title: "Profilo", path: "/profilo" },
  { icon: SlidersHorizontal, title: "Preferenze", path: "/preferenze" },
  { icon: Briefcase, title: "Annunci", path: "/annunci" },
  { icon: ClipboardList, title: "Candidature", path: "/candidature" },
  { icon: Contact, title: "Contatti", path: "/contatti" },
  { icon: Building2, title: "Aziende", path: "/aziende" },
  { icon: ChartColumn, title: "Risultati", path: "/risultati" },
  { icon: Plug, title: "Connettori e plugin", path: "/connettori" },
  { icon: TriangleAlert, title: "Errori", path: "/errori" },
  { icon: Settings, title: "Impostazioni", path: "/settings" },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()
  const { active } = useActiveProfile()
  const supports = useQuery({
    queryKey: ["supports", active?.id],
    queryFn: () =>
      ObligationsService.getSupports({
        path: { profile_id: active?.id ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(active?.id),
  })
  // «Obblighi» sotto Contatti solo con un sostegno attivo (spec Obblighi §3); sempre raggiungibile dalle Preferenze
  const withObligations = (supports.data ?? []).length
    ? baseItems.flatMap((i) =>
        i.path === "/contatti"
          ? [i, { icon: CalendarCheck, title: "Obblighi", path: "/obblighi" }]
          : [i],
      )
    : baseItems
  const items = currentUser?.is_superuser
    ? [...withObligations, { icon: Users, title: "Utenti", path: "/admin" }]
    : withObligations

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main items={items} />
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
