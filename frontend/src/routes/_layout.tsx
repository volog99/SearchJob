import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"
import { useEffect, useState } from "react"
import ActionWatcher from "@/components/Actions/ActionWatcher"
import ErrorsButton from "@/components/AgentErrors/ErrorsButton"
import ChatButton from "@/components/Assistant/ChatButton"
import { Footer } from "@/components/Common/Footer"
import ProfileSwitcher from "@/components/Common/ProfileSwitcher"
import VaultGate from "@/components/Common/VaultGate"
import { OPEN_NOTES } from "@/components/Notes/FromNotes"
import NotesButton from "@/components/Notes/NotesButton"
import NotesPanel from "@/components/Notes/NotesPanel"
import Bell from "@/components/Notifications/Bell"
import AppSidebar from "@/components/Sidebar/AppSidebar"
import ActivityButton from "@/components/Tasks/ActivityButton"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout")({
  component: Layout,
  beforeLoad: async () => {
    if (!isLoggedIn()) {
      throw redirect({
        to: "/login",
      })
    }
  },
})

function Layout() {
  const [notesOpen, setNotesOpen] = useState(false)
  useEffect(() => {
    const open = () => setNotesOpen(true) // «Apri negli appunti» dalle schede collegate
    window.addEventListener(OPEN_NOTES, open)
    return () => window.removeEventListener(OPEN_NOTES, open)
  }, [])
  return (
    <SidebarProvider>
      <AppSidebar />
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-2 border-b bg-background px-4">
          <SidebarTrigger className="-ml-1 text-muted-foreground" />
          <ProfileSwitcher />
          <div className="ml-auto flex shrink-0 items-center gap-1">
            <NotesButton
              open={notesOpen}
              onToggle={() => setNotesOpen((o) => !o)}
            />
            <ActivityButton />
            <ErrorsButton />
            <Bell />
          </div>
        </header>
        <main className="flex-1 p-6 pb-24 md:p-8">
          <div className="mx-auto max-w-7xl">
            <VaultGate>
              <Outlet />
            </VaultGate>
          </div>
        </main>
        <Footer />
        <ChatButton />
        <ActionWatcher />
        {notesOpen && <NotesPanel onClose={() => setNotesOpen(false)} />}
      </SidebarInset>
    </SidebarProvider>
  )
}
