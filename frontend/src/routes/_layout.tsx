// Guscio dell'app (spec 2026-11-10 §4 e §11): intestazione con barra globale, striscia «senza connessione»,
// contenuto, barra di stato in basso; Assistente e Appunti in pannelli laterali aperti dalle icone.
import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"
import { Bot, Search } from "lucide-react"
import { lazy, Suspense, useEffect, useRef, useState } from "react"
import ActionWatcher from "@/components/Actions/ActionWatcher"
import ErrorsButton from "@/components/AgentErrors/ErrorsButton"
import AssistantPanel from "@/components/Assistant/AssistantPanel"
import { useChatSession } from "@/components/Assistant/chatSession"
import GlobalProgress from "@/components/Common/GlobalProgress"
import MaintenanceBanner from "@/components/Common/MaintenanceBanner"
import NotFound from "@/components/Common/NotFound"
import OfflineBanner from "@/components/Common/OfflineBanner"
import ProfileSwitcher from "@/components/Common/ProfileSwitcher"
import StaleInterfaceBanner from "@/components/Common/StaleInterfaceBanner"
import StatusBar from "@/components/Common/StatusBar"
import UpdateBanner from "@/components/Common/UpdateBanner"
import VaultGate, { useVaultLocked } from "@/components/Common/VaultGate"
import { OPEN_NOTES } from "@/components/Notes/FromNotes"
import NotesButton from "@/components/Notes/NotesButton"
import Bell from "@/components/Notifications/Bell"
import useShortcuts from "@/components/Palette/useShortcuts"
import AppSidebar from "@/components/Sidebar/AppSidebar"
import ActivityButton from "@/components/Tasks/ActivityButton"
import { Button } from "@/components/ui/button"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { autoLogin, isLoggedIn } from "@/hooks/useAuth"
import { OPEN_ASSISTANT, OPEN_PALETTE, OPEN_SHORTCUTS } from "@/lib/shortcuts"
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
  useShortcuts() // Ctrl+K, «g» + lettera, «/», «?» (spec 2026-11-11 §5.1)
  const paletteMounted = useMountedOn(OPEN_PALETTE)
  const shortcutsMounted = useMountedOn(OPEN_SHORTCUTS)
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
          document.getElementById("contenuto")?.focus()
        }}
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:text-sm focus:shadow focus:ring-2 focus:ring-ring"
      >
        Salta al contenuto
      </a>
      <AppSidebar />
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-2 border-b bg-background px-4">
          <SidebarTrigger className="-ml-1 text-muted-foreground" />
          <ProfileSwitcher />
          <Button
            variant="outline"
            size="sm"
            aria-label="Cerca ovunque" // nome diverso dai campi «Cerca» delle pagine
            className="ml-2 gap-2 text-muted-foreground max-sm:px-2"
            onClick={() => window.dispatchEvent(new CustomEvent(OPEN_PALETTE))}
          >
            <Search className="size-4" />
            <span className="max-sm:hidden">Cerca</span>
            <kbd
              aria-hidden
              className="rounded border bg-surface-2 px-1 font-mono text-[11px] max-md:hidden"
            >
              Ctrl K
            </kbd>
          </Button>
          <div className="ml-auto flex shrink-0 items-center gap-1">
            <ActivityButton />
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
            <ErrorsButton />
            <Bell />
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
