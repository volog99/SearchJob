import { Link as RouterLink } from "@tanstack/react-router"
import { ChevronsUpDown, LogOut, Settings } from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import useMultiUser from "@/hooks/useMultiUser"
import { getInitials } from "@/utils"

interface UserInfoProps {
  fullName?: string
  email?: string
  /** Nel menu aperto nome ed email vanno a capo e si leggono interi. */
  wrap?: boolean
}

export function UserInfo({ fullName, email, wrap }: UserInfoProps) {
  const fit = wrap ? "break-all" : "truncate"
  return (
    <div className="flex items-center gap-2.5 w-full min-w-0">
      <Avatar className="size-8">
        <AvatarFallback className="bg-secondary text-foreground">
          {getInitials(fullName || "Utente")}
        </AvatarFallback>
      </Avatar>
      <div className="flex flex-col items-start min-w-0 group-data-[collapsible=icon]:hidden">
        <p
          className={`text-sm font-medium w-full ${wrap ? "break-words" : "truncate"}`}
        >
          {fullName}
        </p>
        <p
          className={`text-xs text-muted-foreground w-full ${fit}`}
          title={email}
        >
          {email}
        </p>
      </div>
    </div>
  )
}

export function User({ user }: { user: any }) {
  const { logout } = useAuth()
  const multiUser = useMultiUser()
  const { isMobile, setOpenMobile } = useSidebar()

  if (!user) return null

  const handleMenuClick = () => {
    if (isMobile) {
      setOpenMobile(false)
    }
  }
  const handleLogout = async () => {
    logout()
  }

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton
              size="lg"
              className="data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground"
              data-testid="user-menu"
            >
              {/* nel cassetto del telefono l'email lunga va a capo e si legge intera */}
              <UserInfo
                fullName={user?.full_name}
                email={user?.email}
                wrap={isMobile}
              />
              <ChevronsUpDown className="ml-auto size-4 text-muted-foreground group-data-[collapsible=icon]:hidden" />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            className="w-(--radix-dropdown-menu-trigger-width) min-w-56 rounded-lg"
            side={isMobile ? "bottom" : "right"}
            align="end"
            sideOffset={4}
          >
            <DropdownMenuLabel className="p-0 font-normal">
              <UserInfo fullName={user?.full_name} email={user?.email} wrap />
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <RouterLink to="/settings" onClick={handleMenuClick}>
              <DropdownMenuItem>
                <Settings />
                Impostazioni
              </DropdownMenuItem>
            </RouterLink>
            {multiUser && ( // utente unico: non c'è nulla da cui uscire (spec 2026-11-12)
              <DropdownMenuItem onClick={handleLogout}>
                <LogOut />
                Esci
              </DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
