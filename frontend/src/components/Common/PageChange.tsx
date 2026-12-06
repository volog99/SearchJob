// Al cambio di pagina (C93-C99): il fuoco va sul titolo e il lettore di schermo sente «Pagina: <titolo>».
// Non scatta al primo caricamento (il primo Tab resta «Vai al contenuto») né se cambiano solo i parametri.
import { useRouter } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"

import {
  nextAnnouncement,
  pageChanged,
  pageTitleOf,
  shouldMoveFocus,
} from "@/lib/pageTransition"
import { cleanPath, labelOf, rememberPage } from "@/lib/recentPages"

export default function PageChange() {
  const router = useRouter()
  const [said, setSaid] = useState({ text: "", n: 0 })
  const last = useRef<string | undefined>(undefined)
  useEffect(() => {
    // la pagina già aperta conta come visitata e come punto di partenza: il primo cambio si riconosce
    const start = cleanPath(router.state.location.pathname)
    last.current = start
    const first = labelOf(start)
    if (first) rememberPage({ path: start, label: first })
    return router.subscribe("onResolved", ({ toLocation }) => {
      const to = cleanPath(toLocation.pathname)
      const changed = pageChanged(last.current, to)
      last.current = to
      const label = labelOf(to)
      if (label) rememberPage({ path: to, label })
      if (!changed) return
      // dopo il disegno della pagina nuova: chi ha un campo con fuoco automatico lo tiene
      requestAnimationFrame(() => {
        const title = pageTitleOf()
        if (!title) return
        if (shouldMoveFocus(document.activeElement)) {
          if (!title.hasAttribute("tabindex")) title.tabIndex = -1
          title.focus({ preventScroll: true })
        }
        const text = title.id === "contenuto" ? "" : title.textContent?.trim()
        setSaid((prev) => nextAnnouncement(prev, text ? `Pagina: ${text}` : ""))
      })
    })
  }, [router])
  return (
    <div role="status" className="sr-only" data-testid="annuncio-pagina">
      <span key={said.n}>{said.text}</span>
    </div>
  )
}
