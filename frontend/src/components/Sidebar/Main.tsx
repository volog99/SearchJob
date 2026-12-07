import { Link as RouterLink, useRouterState } from "@tanstack/react-router"
import type { LucideIcon } from "lucide-react"
import { toast } from "sonner"

import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuBadge,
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
  popup?: { name: string; features: string } // la pagina si apre in una finestra a sé
  count?: number // numero vero a destra della voce (0 o assente: niente tondino)
  countLabel?: string // cosa conta, per il lettore di schermo
  attention?: number // domande che aspettano una risposta (tondino a parte, in giallo)
  attentionLabel?: string
}

/** Apre la finestra col nome dato o riprende quella già aperta, senza ricaricarla, e la porta avanti. */
function openWindow(
  path: string,
  { name, features }: NonNullable<Item["popup"]>,
) {
  const win = window.open("", name, features)
  if (!win)
    return toast.error(
      "Il browser ha bloccato la finestra: consenti i popup per SearchJob.",
    )
  if (win.location.pathname !== path) win.location.assign(path)
  win.focus()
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
      {group.label && (
        <SidebarGroupLabel className="h-7 normal-case tracking-normal">
          {group.label}
        </SidebarGroupLabel>
      )}
      <SidebarGroupContent>
        <SidebarMenu className="gap-0.5">
          {group.items.map((item) => (
            <SidebarMenuItem key={item.title}>
              {locked ? (
                <SidebarMenuButton
                  tooltip={item.title}
                  className="h-8"
                  disabled
                  aria-describedby="menu-lock"
                >
                  <item.icon />
                  <span className="group-data-[collapsible=icon]:sr-only">
                    {item.title}
                  </span>
                </SidebarMenuButton>
              ) : item.popup ? (
                <SidebarMenuButton
                  tooltip={item.title}
                  className="h-8"
                  onClick={() => {
                    handleMenuClick()
                    if (item.popup) openWindow(item.path, item.popup)
                  }}
                >
                  <item.icon />
                  <span className="group-data-[collapsible=icon]:sr-only">
                    {item.title}
                  </span>
                </SidebarMenuButton>
              ) : (
                <SidebarMenuButton
                  tooltip={item.title}
                  className="h-8"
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
              {!!item.attention && !locked && (
                <SidebarMenuBadge
                  data-testid="domande-fonti"
                  title={item.attentionLabel}
                  className={`pointer-events-auto bg-warning-soft text-warning ${item.count ? "right-8" : ""}`}
                >
                  {item.attention}
                  <span className="sr-only"> {item.attentionLabel}</span>
                </SidebarMenuBadge>
              )}
              {!!item.count && !locked && (
                <SidebarMenuBadge data-testid="contatore-menu">
                  {item.count}
                  <span className="sr-only"> {item.countLabel}</span>
                </SidebarMenuBadge>
              )}
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  ))
}
