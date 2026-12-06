// Guscio dell'app (spec 2026-11-10 §4 e §11): intestazione con barra globale, striscia «senza connessione»,
// contenuto, barra di stato in basso; Assistente e Appunti in pannelli laterali aperti dalle icone.
import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"
import { Bot } from "lucide-react"
import { lazy, Suspense, useEffect, useRef, useState } from "react"
import ActionWatcher from "@/components/Actions/ActionWatcher"
import AssistantPanel from "@/components/Assistant/AssistantPanel"
import { useChatSession } from "@/components/Assistant/chatSession"
import Breadcrumbs from "@/components/Common/Breadcrumbs"
import GlobalProgress from "@/components/Common/GlobalProgress"
import HeaderClock from "@/components/Common/HeaderClock"
import MaintenanceBanner from "@/components/Common/MaintenanceBanner"
import NotFound from "@/components/Common/NotFound"
import OfflineBanner from "@/components/Common/OfflineBanner"
import PageChange from "@/components/Common/PageChange"
import ProfileSwitcher from "@/components/Common/ProfileSwitcher"
import StaleInterfaceBanner from "@/components/Common/StaleInterfaceBanner"
import StatusBar from "@/components/Common/StatusBar"
import UpdateBanner from "@/components/Common/UpdateBanner"
import VaultGate, {
  FirstRun,
  useVaultLocked,
  useVaultView,
} from "@/components/Common/VaultGate"
import { OPEN_NOTES } from "@/components/Notes/FromNotes"
import NotesButton from "@/components/Notes/NotesButton"
import NoticesButton from "@/components/Notices/NoticesButton"
import useShortcuts from "@/components/Palette/useShortcuts"
import AppSidebar from "@/components/Sidebar/AppSidebar"
import { Button } from "@/components/ui/button"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import useAuth, { autoLogin, isLoggedIn } from "@/hooks/useAuth"
import { confirmCloseHandler } from "@/lib/confirmClose"
import { pageTitleOf } from "@/lib/pageTransition"
import { OPEN_ASSISTANT, OPEN_PALETTE, OPEN_SHORTCUTS } from "@/lib/shortcuts"
import { applyTextSize, readTextSize } from "@/lib/textSize"
import { cn } from "@/lib/utils"

// pesanti e aperti di rado: si scaricano solo al primo uso (P1)
const ChatPanel = lazy(() => import("@/components/Assistant/ChatPanel"))
const NotesPanel = lazy(() => import("@/components/Notes/NotesPanel"))
// palette ed elenco delle scorciatoie: si scaricano al primo uso, non all'apertura dell'app
const CommandPalette = lazy(() => import("@/components/Palette/CommandPalette"))
const ShortcutsHelp = lazy(() => import("@/components/Palette/Shortcuts"))

/** Vero dal primo evento `name` in poi: il componente pigro si monta lì e ascolta da solo i successivi. */
function useMountedOn(name: string) {
  const [mounted, setMounted] = useState(false)
  useEffect(() => {
    const on = () => setMounted(true)
    window.addEventListener(name, on)
    return () => window.removeEventListener(name, on)
  }, [name])
  return mounted
}

export const Route = createFileRoute("/_layout")({
  component: Layout,
  notFoundComponent: NotFound,
  beforeLoad: async () => {
    // utente unico: si entra dritti nel Pannello, il token arriva senza password (spec 2026-11-12)
    if (!isLoggedIn() && !(await autoLogin())) {
      throw redirect({
        to: "/login",
      })
    }
  },
})

function Layout() {
  const [notesOpen, setNotesOpen] = useState(false)
  const [assistantOpen, setAssistantOpen] = useState(false)
  const chat = useChatSession() // la conversazione sopravvive alla chiusura del pannello (F4)
  const assistantButton = useRef<HTMLButtonElement>(null)
  const locked = useVaultLocked()
  useEffect(() => {
    const open = () => setNotesOpen(true) // «Apri negli appunti» dalle schede collegate
    window.addEventListener(OPEN_NOTES, open)
    return () => window.removeEventListener(OPEN_NOTES, open)
  }, [])
  useEffect(() => {
    const open = () => setAssistantOpen(true) // dalla palette dei comandi
    window.addEventListener(OPEN_ASSISTANT, open)
    return () => window.removeEventListener(OPEN_ASSISTANT, open)
  }, [])
  const { user } = useAuth()
  useEffect(() => applyTextSize(readTextSize(user?.id)), [user?.id])
  useEffect(() => {
    window.addEventListener("beforeunload", confirmCloseHandler)
    return () => window.removeEventListener("beforeunload", confirmCloseHandler)
  }, [])
  useShortcuts() // Ctrl+K, «g» + lettera, «/», «?» (spec 2026-11-11 §5.1)
  const paletteMounted = useMountedOn(OPEN_PALETTE)
  const shortcutsMounted = useMountedOn(OPEN_SHORTCUTS)
  const first = useVaultView()
  // primo avvio: una pagina a sé, senza barra laterale né barra di stato, così non si esce a metà dal giro
  if (first.view === "wizard")
    return <FirstRun vaultReady={Boolean(first.data?.initialized)} />
  return (
    <SidebarProvider
      // cassaforte chiusa: la barra laterale resta visibile ma attenuata
      className={cn(locked && "[&_[data-slot=sidebar]]:opacity-60")}
    >
      {/* primo elemento con Tab: si salta menu e intestazione (G14) */}
      {/* biome-ignore lint/a11y/useValidAnchor: il link di salto resta un link; il clic sposta anche il fuoco */}
      <a
        href="#contenuto"
        onClick={(e) => {
          e.preventDefault() // il fuoco va davvero al contenuto, non solo il punto di partenza
          const target = pageTitleOf() // il titolo della pagina, o il contenuto se non c'è
          if (target && !target.hasAttribute("tabindex")) target.tabIndex = -1
          target?.focus()
        }}
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:text-sm focus:shadow focus:ring-2 focus:ring-ring"
      >
        Vai al contenuto
      </a>
      <PageChange />
      <AppSidebar />
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background px-4">
          <SidebarTrigger className="-ml-1 text-muted-foreground" />
          <div className="min-w-0 max-w-56 flex-1 md:hidden">
            <ProfileSwitcher where="header" />
          </div>
          <Breadcrumbs />
          <HeaderClock />
          <div className="ml-auto flex shrink-0 items-center gap-1 lg:ml-0">
            <NotesButton
              open={notesOpen}
              onToggle={() => setNotesOpen((o) => !o)}
            />
            <Button
              ref={assistantButton}
              variant="ghost"
              size="icon"
              aria-label="Assistente"
              aria-pressed={assistantOpen}
              onClick={() => setAssistantOpen((o) => !o)}
            >
              <Bot className="size-5" />
            </Button>
            <NoticesButton />
          </div>
          <GlobalProgress />
        </header>
        <OfflineBanner />
        <StaleInterfaceBanner />
        <UpdateBanner />
        <MaintenanceBanner />
        <main
          id="contenuto"
          tabIndex={-1}
          className="flex-1 p-6 outline-none md:p-8"
        >
          <div className="mx-auto max-w-7xl">
            <VaultGate>
              <Outlet />
            </VaultGate>
          </div>
        </main>
        <StatusBar />
        <AssistantPanel
          open={assistantOpen}
          onOpenChange={setAssistantOpen}
          returnFocusTo={assistantButton}
        >
          <Suspense fallback={null}>
            <ChatPanel session={chat} />
          </Suspense>
        </AssistantPanel>
        <ActionWatcher />
        <Suspense fallback={null}>
          {paletteMounted && <CommandPalette defaultOpen />}
          {shortcutsMounted && <ShortcutsHelp defaultOpen />}
        </Suspense>
        {notesOpen && (
          <Suspense fallback={null}>
            <NotesPanel onClose={() => setNotesOpen(false)} />
          </Suspense>
        )}
      </SidebarInset>
    </SidebarProvider>
  )
}
