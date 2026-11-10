// Barra laterale (grafica M4): modo in base alla larghezza, voce attiva, tooltip solo a icone.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"

import { isActiveItem } from "../../src/components/Sidebar/active"
import { viewportMode } from "../../src/hooks/useMobile"
import { mount, registerDom, unregisterDom } from "./dom"

let S: typeof import("../../src/components/ui/sidebar")

beforeAll(async () => {
  registerDom()
  // Radix (Sheet, Tooltip) va importato dopo il DOM (regola 208)
  S = await import("../../src/components/ui/sidebar")
})
afterAll(unregisterDom)

function setWidth(width: number) {
  Object.defineProperty(window, "innerWidth", {
    value: width,
    configurable: true,
    writable: true,
  })
  window.dispatchEvent(new Event("resize"))
}

function Tree() {
  return (
    <S.SidebarProvider>
      <S.Sidebar collapsible="icon">
        <S.SidebarMenu>
          <S.SidebarMenuItem>
            <S.SidebarMenuButton tooltip="Annunci" isActive>
              <span>Annunci</span>
            </S.SidebarMenuButton>
          </S.SidebarMenuItem>
        </S.SidebarMenu>
      </S.Sidebar>
      <S.SidebarTrigger />
    </S.SidebarProvider>
  )
}

describe("modo della barra in base alla larghezza", () => {
  test("telefono sotto 768, icone tra 768 e 1023, intera da 1024", () => {
    expect(viewportMode(390)).toBe("phone")
    expect(viewportMode(767)).toBe("phone")
    expect(viewportMode(768)).toBe("tablet")
    expect(viewportMode(1023)).toBe("tablet")
    expect(viewportMode(1024)).toBe("desktop")
    expect(viewportMode(1366)).toBe("desktop")
  })

  test("1366: barra intera, con il pulsante del menu e senza tooltip", () => {
    setWidth(1366)
    const { container, unmount } = mount(<Tree />)
    const bar = container.querySelector("[data-slot=sidebar]")
    expect(bar?.getAttribute("data-state")).toBe("expanded")
    expect(container.querySelector("[data-sidebar=trigger]")).not.toBeNull()
    const button = container.querySelector("[data-sidebar=menu-button]")
    expect(button?.hasAttribute("data-state")).toBe(false)
    unmount()
  })

  test("900: solo icone (56 px) con tooltip, senza pulsante del menu", () => {
    setWidth(900)
    const { container, unmount } = mount(<Tree />)
    const bar = container.querySelector("[data-slot=sidebar]")
    expect(bar?.getAttribute("data-state")).toBe("collapsed")
    expect(bar?.getAttribute("data-collapsible")).toBe("icon")
    expect(container.querySelector("[data-sidebar=trigger]")).toBeNull()
    const button = container.querySelector("[data-sidebar=menu-button]")
    expect(button?.getAttribute("data-state")).toBe("closed")
    unmount()
  })

  test("390: niente barra fissa, il pulsante apre il cassetto con «Chiudi»", async () => {
    setWidth(390)
    const { container, unmount } = mount(<Tree />)
    expect(container.querySelector("[data-slot=sidebar]")).toBeNull()
    const trigger = container.querySelector<HTMLButtonElement>(
      "[data-sidebar=trigger]",
    )
    expect(trigger).not.toBeNull()
    await act(async () => {
      trigger?.click()
      await new Promise((r) => setTimeout(r, 0))
    })
    const drawer = document.querySelector("[data-mobile=true]")
    expect(drawer).not.toBeNull()
    const close = Array.from(document.querySelectorAll("button")).find(
      (b) => b.textContent?.trim() === "Chiudi",
    )
    expect(close).toBeDefined()
    unmount()
  })

  test("si adatta quando la finestra cambia larghezza", () => {
    setWidth(1366)
    const { container, unmount } = mount(<Tree />)
    act(() => setWidth(900))
    expect(
      container
        .querySelector("[data-slot=sidebar]")
        ?.getAttribute("data-state"),
    ).toBe("collapsed")
    unmount()
  })
})

describe("voce attiva", () => {
  test("la pagina corrente o una delle sue schede accende la voce", () => {
    const item = {
      title: "Candidature",
      path: "/candidature",
      also: ["/risultati", "/offerte"],
    }
    expect(isActiveItem(item, "/candidature")).toBe(true)
    expect(isActiveItem(item, "/risultati")).toBe(true)
    expect(isActiveItem(item, "/annunci")).toBe(false)
    expect(isActiveItem({ title: "Pannello", path: "/" }, "/")).toBe(true)
  })

  test("la voce attiva ha sfondo primario tenue e barra a sinistra", () => {
    setWidth(1366)
    const { container, unmount } = mount(<Tree />)
    const button = container.querySelector("[data-sidebar=menu-button]")
    expect(button?.getAttribute("data-active")).toBe("true")
    const cls = button?.className ?? ""
    expect(cls).toContain("data-[active=true]:bg-primary-soft")
    expect(cls).toContain("data-[active=true]:before:")
    unmount()
  })
})
