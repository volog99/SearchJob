import { sessionSignal } from "@/lib/cancel"
/** Legge uno stream SSE da una POST autenticata (EventSource non supporta POST né l'header Authorization). */
export type ChatEvent = {
  type: "step" | "message" | "error"
  label?: string
  message?: {
    id: string
    role: string
    content: string
    data: Record<string, unknown> | null
  }
}

export async function postStream(
  path: string,
  body: unknown,
  onEvent: (e: ChatEvent) => void,
): Promise<void> {
  const res = await fetch(`${import.meta.env.VITE_API_URL ?? ""}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${localStorage.getItem("access_token") ?? ""}`,
    },
    body: JSON.stringify(body),
    signal: sessionSignal(), // all'uscita la lettura si ferma (F14)
  })
  if (!res.ok || !res.body) {
    const detail = await res.json().catch(() => null)
    throw new Error(detail?.detail ?? `Errore ${res.status}`)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let end = buffer.indexOf("\n\n")
    while (end >= 0) {
      const block = buffer.slice(0, end)
      buffer = buffer.slice(end + 2)
      const data = block
        .split("\n")
        .filter((l) => l.startsWith("data: "))
        .map((l) => l.slice(6))
        .join("\n")
      if (data) onEvent(JSON.parse(data) as ChatEvent)
      end = buffer.indexOf("\n\n")
    }
  }
}
