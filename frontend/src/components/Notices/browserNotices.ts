// Notifiche del browser (spec funzioni prima del collaudo §2.5, T5): `Notification` di serie, chiesta con un clic in
// Impostazioni › Notifiche, solo a pagina aperta. Ripetono le notizie nuove della campanella; nessun server esterno.

/** Canali di un evento in `notify_events`: assente = acceso. Con «in app» spento tacciono anche gli altri. */
export type Channels = { app?: boolean; sistema?: boolean; browser?: boolean }

type News = {
  id: string
  kind: string
  title: string
  read: boolean
  link?: string | null
  system?: boolean // già mostrata dal sistema operativo: mai due avvisi per la stessa notizia
  outside_title?: string // titolo vero solo per i tipi sicuri, generico per gli altri (lo decide il server)
}

export type Permission = NotificationPermission | "unsupported"

export const BROWSER_BODY = "Dettagli in SearchJob, negli «Avvisi» in alto."

export function browserOn(
  events: Record<string, Channels> | null | undefined,
  kind: string,
): boolean {
  const ch = events?.[kind]
  return ch?.app !== false && ch?.browser !== false
}

/**
 * Notizie da mostrare: non lette, mai viste in questa pagina, non già mostrate dal sistema operativo, con il canale
 * «browser» acceso. Si chiama solo a impostazioni caricate (altrimenti i canali spenti non si vedono). Al primo giro
 * (`seen` vuoto e `primed` falso) si segnano come viste senza mostrarle: niente raffica di arretrati all'apertura.
 */
export function freshNotices(
  items: News[],
  seen: Set<string>,
  primed: boolean,
  events: Record<string, Channels> | null | undefined,
): News[] {
  const fresh = items.filter((n) => !seen.has(n.id))
  for (const n of fresh) seen.add(n.id)
  if (!primed) return []
  return fresh.filter((n) => !n.read && !n.system && browserOn(events, n.kind))
}

export function browserPermission(): Permission {
  if (typeof window === "undefined" || !("Notification" in window))
    return "unsupported"
  return window.Notification.permission
}

/** Mostra la notizia; il clic riporta alla pagina e apre il suo link con `open` (il router dell'app). */
export function showBrowserNotice(
  n: News,
  open: (link: string | null | undefined) => void,
): void {
  if (browserPermission() !== "granted") return
  try {
    // il titolo è testo: Notification non interpreta HTML
    const note = new window.Notification(
      (n.outside_title || "Un avviso nuovo in SearchJob").slice(0, 80),
      { body: BROWSER_BODY, tag: n.id },
    )
    note.onclick = () => {
      window.focus()
      open(n.link)
      note.close()
    }
  } catch {
    // alcuni browser (Chrome su Android) vogliono un service worker: resta la campanella
  }
}
