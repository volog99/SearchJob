import {
  Activity,
  Briefcase,
  Building2,
  CalendarCheck,
  ClipboardCheck,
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
import DisabledHint from "@/components/Common/DisabledHint"
import { menuLockHint } from "@/components/Common/disabledReasons"
import { Logo } from "@/components/Common/Logo"
import { useVaultStatus } from "@/components/Common/VaultGate"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import useMultiUser from "@/hooks/useMultiUser"
import { type Group, Main } from "./Main"
import { User } from "./User"

const GROUPS: Group[] = [
  {
    label: "Oggi",
    items: [{ icon: LayoutDashboard, title: "Pannello", path: "/" }],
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
  const multiUser = useMultiUser() // utente unico: niente pagina Utenti (spec 2026-11-12)
  // durante la procedura guidata i link non porterebbero da nessuna parte: spenti, con il motivo
  const lock = menuLockHint(useVaultStatus().data)
  const bottom: Group = {
    label: "Sistema",
    items: [
      {
        icon: Plug,
        title: "Collegamenti",
        path: "/collegamenti",
        also: ["/connettori"],
      },
      { icon: Settings, title: "Impostazioni", path: "/settings" },
      // finestra a sé, anche in utente unico: lì l'utente è l'amministratore
      ...(currentUser?.is_superuser
        ? [
            {
              icon: Activity,
              title: "Monitor",
              path: "/monitor",
              popup: {
                name: "searchjob-monitor",
                features: "popup,width=420,height=600",
              },
            },
            {
              icon: ClipboardCheck,
              title: "Collaudo",
              path: "/collaudo",
              popup: {
                name: "searchjob-collaudo",
                features: "popup,width=560,height=820",
              },
            },
          ]
        : []),
      ...(currentUser?.is_superuser && multiUser
        ? [{ icon: Users, title: "Utenti", path: "/admin" }]
        : []),
    ],
  }

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="h-16 justify-center px-4 group-data-[collapsible=icon]:items-center group-data-[collapsible=icon]:px-0">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        {lock && (
          <div className="px-4 group-data-[collapsible=icon]:hidden">
            <DisabledHint id="menu-lock" reason={lock} />
          </div>
        )}
        <Main groups={GROUPS} locked={!!lock} />
        <div className="mt-auto">
          <Main groups={[bottom]} locked={!!lock} />
        </div>
      </SidebarContent>
      <SidebarFooter>
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
