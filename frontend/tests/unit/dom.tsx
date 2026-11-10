// Aiuti per i test con DOM (happy-dom) e orologio finto: timer e requestAnimationFrame avanzano solo a mano.
import { GlobalRegistrator } from "@happy-dom/global-registrator"
import { act, type ReactNode } from "react"
import { createRoot } from "react-dom/client"

type Timer = { id: number; at: number; fn: (t: number) => void }
type Globals = Record<string, unknown>

export function registerDom() {
  if (!GlobalRegistrator.isRegistered) GlobalRegistrator.register()
  ;(globalThis as Globals).IS_REACT_ACT_ENVIRONMENT = true
}

export function unregisterDom() {
  if (GlobalRegistrator.isRegistered) GlobalRegistrator.unregister()
}

/** «Riduci movimento» acceso o spento per i test (window.matchMedia). */
export function setReducedMotion(reduced: boolean) {
  window.matchMedia = ((query: string) =>
    ({
      matches: reduced && query.includes("prefers-reduced-motion"),
      media: query,
      onchange: null,
      addEventListener() {},
      removeEventListener() {},
      addListener() {},
      removeListener() {},
      dispatchEvent: () => false,
    }) as MediaQueryList) as typeof window.matchMedia
}

/** Orologio finto: setTimeout e requestAnimationFrame (16 ms a fotogramma) scattano con `advance(ms)`. */
export function fakeClock() {
  const g = globalThis as Globals
  const saved = {
    setTimeout: g.setTimeout,
    clearTimeout: g.clearTimeout,
    requestAnimationFrame: g.requestAnimationFrame,
    cancelAnimationFrame: g.cancelAnimationFrame,
    now: performance.now,
  }
  let now = 0
  let seq = 0
  const queue: Timer[] = []
  g.setTimeout = (fn: () => void, ms = 0) => {
    const id = ++seq
    queue.push({ id, at: now + ms, fn })
    return id
  }
  g.clearTimeout = (id: number) => {
    const i = queue.findIndex((t) => t.id === id)
    if (i >= 0) queue.splice(i, 1)
  }
  g.requestAnimationFrame = (fn: (t: number) => void) => {
    const id = ++seq
    queue.push({ id, at: now + 16, fn })
    return id
  }
  g.cancelAnimationFrame = g.clearTimeout
  performance.now = () => now
  const advance = (ms: number) => {
    const end = now + ms
    act(() => {
      for (;;) {
        const due = queue.filter((t) => t.at <= end).sort((a, b) => a.at - b.at)
        if (!due.length) break
        const t = due[0]
        queue.splice(queue.indexOf(t), 1)
        now = t.at
        t.fn(now)
      }
      now = end
    })
  }
  const restore = () => {
    g.setTimeout = saved.setTimeout
    g.clearTimeout = saved.clearTimeout
    g.requestAnimationFrame = saved.requestAnimationFrame
    g.cancelAnimationFrame = saved.cancelAnimationFrame
    performance.now = saved.now as () => number
  }
  return { advance, restore, time: () => now }
}

export function mount(node: ReactNode) {
  const container = document.createElement("div")
  document.body.appendChild(container)
  const root = createRoot(container)
  act(() => root.render(node))
  return {
    container,
    rerender: (next: ReactNode) => act(() => root.render(next)),
    unmount: () => {
      act(() => root.unmount())
      container.remove()
    },
  }
}
