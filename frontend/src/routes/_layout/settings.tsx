import { createFileRoute } from "@tanstack/react-router"
import { PageLoading } from "@/components/Common/PageState"
import AssistantSection from "@/components/Settings/AssistantSection"
import ConnectorsSection from "@/components/Settings/ConnectorsSection"
import MailSection from "@/components/Settings/MailSection"
import ProvidersSection from "@/components/Settings/ProvidersSection"
import RolesSection from "@/components/Settings/RolesSection"
import SearchApplySection from "@/components/Settings/SearchApplySection"
import LimitsSection from "@/components/Sources/LimitsSection"
import ChangePassword from "@/components/UserSettings/ChangePassword"
import DeleteAccount from "@/components/UserSettings/DeleteAccount"
import UserInformation from "@/components/UserSettings/UserInformation"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useAuth from "@/hooks/useAuth"

const tabsConfig = [
  { value: "provider", title: "Provider AI", component: ProvidersSection },
  { value: "ruoli", title: "Ruoli AI", component: RolesSection },
  { value: "mail", title: "Email candidature", component: MailSection },
  {
    value: "ricerca",
    title: "Ricerca e candidature",
    component: SearchApplySection,
  },
  { value: "fonti", title: "Fonti annunci", component: LimitsSection },
  {
    value: "connettori",
    title: "Connettori e plugin",
    component: ConnectorsSection,
  },
  { value: "assistente", title: "Assistente", component: AssistantSection },
  { value: "my-profile", title: "Account", component: UserInformation },
  { value: "password", title: "Password", component: ChangePassword },
  { value: "danger-zone", title: "Elimina account", component: DeleteAccount },
]

export const Route = createFileRoute("/_layout/settings")({
  component: UserSettings,
  head: () => ({
    meta: [
      {
        title: "Impostazioni - SearchJob",
      },
    ],
  }),
})

function UserSettings() {
  const { user: currentUser } = useAuth()
  const finalTabs = currentUser?.is_superuser
    ? tabsConfig.filter((t) => t.value !== "danger-zone") // l'amministratore non elimina il proprio account
    : tabsConfig.filter((t) => t.value !== "assistente") // modalità sviluppatore: solo amministratore

  if (!currentUser) return <PageLoading />

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Impostazioni</h1>
        <p className="text-muted-foreground">Provider AI, ruoli e account</p>
      </div>

      <Tabs defaultValue="provider">
        <TabsList>
          {finalTabs.map((tab) => (
            <TabsTrigger key={tab.value} value={tab.value}>
              {tab.title}
            </TabsTrigger>
          ))}
        </TabsList>
        {finalTabs.map((tab) => (
          <TabsContent key={tab.value} value={tab.value}>
            <tab.component />
          </TabsContent>
        ))}
      </Tabs>
    </div>
  )
}
