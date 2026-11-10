// Un solo modo di trasformare un errore in una frase per l'utente (spec Fase 10 §10.5).
type Detail = string | { msg?: string }[] | undefined

function fromDetail(detail: Detail): string | null {
  if (typeof detail === "string" && detail) return detail
  if (Array.isArray(detail) && detail.length)
    return (
      detail
        .map((d) => d.msg ?? "")
        .filter(Boolean)
        .join("; ") || null
    )
  return null
}

export function errorText(
  err: unknown,
  fallback = "Operazione non riuscita",
): string {
  const e = err as {
    response?: { status?: number; data?: { detail?: Detail } }
    body?: { detail?: Detail }
    isAxiosError?: boolean
    message?: string
  }
  const detail =
    fromDetail(e?.response?.data?.detail) ?? fromDetail(e?.body?.detail)
  if (detail) return detail
  if (e?.response?.status === 403) return "Lo può fare solo l'amministratore"
  if (e?.response?.status === 409)
    return "Sblocca la cassaforte o riprova: l'operazione è in conflitto"
  if (e?.response?.status)
    return `Il server ha risposto con un errore (${e.response.status}).`
  if (e?.isAxiosError)
    return "Impossibile contattare il server: controlla la connessione."
  if (
    err instanceof Error &&
    e.message &&
    !/^(Network Error|Request failed)/.test(e.message)
  )
    return e.message
  return fallback
}
