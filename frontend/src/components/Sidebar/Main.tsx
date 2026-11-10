import { Link as RouterLink, useRouterState } from "@tanstack/react-router"
import type { LucideIcon } from "lucide-react"

import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"
import { isActiveItem } from "./active"

export type Item = {
  icon: LucideIcon
  title: string
  path: string
  also?: string[] // altre pagine che accendono questa voce (es. le schede di Candidature)
}

export type Group = { label?: string; items: Item[] }

// Menu a gruppi (spec Fase 10 §10.2), dal blocco shadcn sidebar-02 (MIT): etichetta per gruppo
// `locked`: voci spente con il motivo (id del testo «menu-lock»), es. durante la procedura guidata.
export function Main({
  groups,
  locked = false,
}: {
  groups: Group[]
  locked?: boolean
}) {
  const { isMobile, setOpenMobile } = useSidebar()
  const currentPath = useRouterState().location.pathname
  const handleMenuClick = () => {
    if (isMobile) setOpenMobile(false)
  }
  return groups.map((group) => (
    <SidebarGroup key={group.label ?? group.items[0]?.path}>
      {group.label && <SidebarGroupLabel>{group.label}</SidebarGroupLabel>}
      <SidebarGroupContent>
        <SidebarMenu>
          {group.items.map((item) => (
            <SidebarMenuItem key={item.title}>
              {locked ? (
                <SidebarMenuButton
                  tooltip={item.title}
                  disabled
                  aria-describedby="menu-lock"
                >
                  <item.icon />
                  <span className="group-data-[collapsible=icon]:sr-only">
                    {item.title}
                  </span>
                </SidebarMenuButton>
              ) : (
                <SidebarMenuButton
                  tooltip={item.title}
                  isActive={isActiveItem(item, currentPath)}
                  asChild
                >
                  <RouterLink to={item.path} onClick={handleMenuClick}>
                    <item.icon />
                    <span className="group-data-[collapsible=icon]:sr-only">
                      {item.title}
                    </span>
                  </RouterLink>
                </SidebarMenuButton>
              )}
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  ))
}
