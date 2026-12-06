// Gli avvisi arrivano dal server con un indirizzo come «/candidature?app=…»: il router vuole percorso e parametri
// separati. Un indirizzo che non comincia con «/» (o con «//») non porta fuori dall'app: va al Pannello.

export function splitLink(link: string | null | undefined): {
  to: string
  search: Record<string, string>
} {
  const raw = link ?? ""
  if (!raw.startsWith("/") || raw.startsWith("//"))
    return { to: "/", search: {} }
  const [path, query = ""] = raw.split("#")[0].split("?")
  return {
    to: path || "/",
    search: Object.fromEntries(new URLSearchParams(query)),
  }
}

/** Frase per il lettore di schermo sul pulsante «Avvisi». */
export function noticesLabel(todo: number, unread: number): string {
  const parts: string[] = []
  if (todo) parts.push(`${todo} da fare tu`)
  if (unread)
    parts.push(
      `${unread} ${unread === 1 ? "notizia non letta" : "notizie non lette"}`,
    )
  return parts.length ? `Avvisi, ${parts.join(", ")}` : "Avvisi"
}
