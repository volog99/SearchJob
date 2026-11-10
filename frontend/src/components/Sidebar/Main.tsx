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

export type Item = {
  icon: LucideIcon
  title: string
  path: string
  also?: string[] // altre pagine che accendono questa voce (es. le schede di Candidature)
}

export type Group = { label?: string; items: Item[] }

// Menu a gruppi (spec Fase 10 §10.2), dal blocco shadcn sidebar-02 (MIT): etichetta per gruppo
export function Main({ groups }: { groups: Group[] }) {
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
              <SidebarMenuButton
                tooltip={item.title}
                isActive={
                  currentPath === item.path ||
                  (item.also ?? []).includes(currentPath)
                }
                asChild
              >
                <RouterLink to={item.path} onClick={handleMenuClick}>
                  <item.icon />
                  <span>{item.title}</span>
                </RouterLink>
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  ))
}
