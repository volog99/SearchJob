// Barra laterale a gruppi (spec ridisegno R2): Lavoro / Io / Sistema, con «Cerca o esegui» (Ctrl K) in cima.
import { useQuery } from "@tanstack/react-query"
import {
  Activity,
  BarChart3,
  Briefcase,
  Building2,
  CalendarCheck,
  ClipboardCheck,
  ClipboardList,
  Contact,
  FileText,
  LayoutDashboard,
  Plug,
  Search,
  Settings,
  SlidersHorizontal,
  UserRound,
  Users,
} from "lucide-react"
import { DashboardService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { menuLockHint } from "@/components/Common/disabledReasons"
import { Logo } from "@/components/Common/Logo"
import ProfileSwitcher from "@/components/Common/ProfileSwitcher"
import { useVaultStatus } from "@/components/Common/VaultGate"
import {
  attentionCount,
  useProfileLearning,
} from "@/components/Sources/Learn/useProfileLearning"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import useMultiUser from "@/hooks/useMultiUser"
import { K } from "@/lib/queryKeys"
import { OPEN_PALETTE } from "@/lib/shortcuts"
import { Firma } from "./Firma"
import { type Group, Main } from "./Main"
import { User } from "./User"

const groups = (annunci: number, domande: number): Group[] => [
  {
    label: "Lavoro",
    items: [
      { icon: LayoutDashboard, title: "Pannello", path: "/" },
      {
        icon: Briefcase,
        title: "Annunci",
        path: "/annunci",
        count: annunci,
        countLabel: "nuovi sopra la soglia",
        attention: domande,
        attentionLabel: "Una domanda per te in Fonti",
      },
      { icon: Building2, title: "Aziende", path: "/aziende" },
      {
        icon: ClipboardList,
        title: "Candidature",
        path: "/candidature",
        also: ["/offerte", "/candidatura"],
      },
      { icon: Contact, title: "Contatti", path: "/contatti" },
      {
        icon: BarChart3,
        title: "Statistiche",
        path: "/statistiche",
        also: ["/risultati"],
      },
    ],
  },
  {
    label: "Io",
    items: [
      { icon: FileText, title: "CV", path: "/cv" },
      { icon: UserRound, title: "Profilo", path: "/profilo" },
      { icon: SlidersHorizontal, title: "Preferenze", path: "/preferenze" },
      { icon: CalendarCheck, title: "Obblighi", path: "/obblighi" },
    ],
  },
]

/** Annunci nuovi con voto da avviso: numero vero dal server; senza profilo o in errore, niente tondino. */
function useMenuCounts(): number {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const q = useQuery({
    queryKey: [K.jobs, id, "menu"],
    queryFn: () =>
      DashboardService.readMenuCounts({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
    refetchInterval: 120_000,
    meta: { errorToast: false },
  })
  return q.data?.annunci ?? 0
}

/** Fonti che aspettano una risposta («Impara un sito»); senza profilo o in errore, niente tondino. */
function useLearningAttention(): number {
  const { active } = useActiveProfile()
  return attentionCount(useProfileLearning(active?.id ?? "").data)
}

export function AppSidebar() {
  const { user: currentUser } = useAuth()
  const counts = useMenuCounts()
  const questions = useLearningAttention()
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
      <SidebarHeader className="h-11 justify-center px-4 group-data-[collapsible=icon]:items-center group-data-[collapsible=icon]:px-0">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup className="pb-0">
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="Cerca ovunque (Ctrl K)"
                aria-label="Cerca ovunque" // nome diverso dai campi «Cerca» delle pagine
                className="border-border-strong text-muted-foreground border"
                onClick={() =>
                  window.dispatchEvent(new CustomEvent(OPEN_PALETTE))
                }
              >
                <Search aria-hidden="true" />
                <span className="group-data-[collapsible=icon]:sr-only">
                  Cerca o esegui
                </span>
                <kbd
                  aria-hidden
                  className="bg-surface-2 ml-auto rounded border px-1 font-mono text-[11px] group-data-[collapsible=icon]:hidden"
                >
                  Ctrl K
                </kbd>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroup>
        {lock && (
          <div className="px-4 group-data-[collapsible=icon]:hidden">
            <DisabledHint id="menu-lock" reason={lock} />
          </div>
        )}
        <Main groups={groups(counts, questions)} locked={!!lock} />
        <div className="mt-auto">
          <Main groups={[bottom]} locked={!!lock} />
        </div>
      </SidebarContent>
      <SidebarFooter>
        <ProfileSwitcher />
        <User user={currentUser} />
        <Firma />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
