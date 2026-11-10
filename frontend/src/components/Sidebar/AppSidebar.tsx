import {
  Briefcase,
  Building2,
  CalendarCheck,
  ClipboardList,
  Contact,
  FileText,
  LayoutDashboard,
  Plug,
  Settings,
  SlidersHorizontal,
  UserRound,
  Users,
} from "lucide-react"
import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { type Group, Main } from "./Main"
import { User } from "./User"

const GROUPS: Group[] = [
  {
    label: "Oggi",
    items: [{ icon: LayoutDashboard, title: "Dashboard", path: "/" }],
  },
  {
    label: "La mia ricerca",
    items: [
      { icon: Briefcase, title: "Annunci", path: "/annunci" },
      {
        icon: ClipboardList,
        title: "Candidature",
        path: "/candidature",
        also: ["/risultati", "/offerte"],
      },
      { icon: Building2, title: "Aziende", path: "/aziende" },
    ],
  },
  {
    label: "Io",
    items: [
      { icon: UserRound, title: "Profilo", path: "/profilo" },
      { icon: FileText, title: "Crea CV", path: "/cv" },
      { icon: SlidersHorizontal, title: "Preferenze", path: "/preferenze" },
    ],
  },
  {
    label: "Persone e scadenze",
    items: [
      { icon: Contact, title: "Contatti", path: "/contatti" },
      { icon: CalendarCheck, title: "Obblighi", path: "/obblighi" },
    ],
  },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()
  const bottom: Group = {
    items: [
      {
        icon: Plug,
        title: "Collegamenti",
        path: "/collegamenti",
        also: ["/connettori"],
      },
      { icon: Settings, title: "Impostazioni", path: "/settings" },
      ...(currentUser?.is_superuser
        ? [{ icon: Users, title: "Utenti", path: "/admin" }]
        : []),
    ],
  }

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main groups={GROUPS} />
        <div className="mt-auto">
          <Main groups={[bottom]} />
        </div>
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
