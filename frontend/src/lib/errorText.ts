// Un solo modo di trasformare un errore in una frase per l'utente (spec Fase 10 §10.5).
type Issue = { msg?: string; type?: string; ctx?: Record<string, unknown> }
type Detail = string | Issue[] | undefined

const num = (v: unknown) => String(v).replace(".", ",")

// Errori di validazione di Pydantic (422): mai il testo inglese o il JSON grezzo all'utente.
const ISSUES: Record<string, (ctx: Record<string, unknown>) => string> = {
  greater_than_equal: (c) => `deve essere almeno ${num(c.ge)}`,
  greater_than: (c) => `deve essere più di ${num(c.gt)}`,
  less_than_equal: (c) => `deve essere al massimo ${num(c.le)}`,
  less_than: (c) => `deve essere meno di ${num(c.lt)}`,
  int_parsing: () => "deve essere un numero intero",
  int_from_float: () => "deve essere un numero intero",
  float_parsing: () => "deve essere un numero",
  bool_parsing: () => "deve essere sì o no",
  string_too_long: (c) =>
    `testo troppo lungo (al massimo ${c.max_length} caratteri)`,
  string_too_short: (c) =>
    `testo troppo corto (almeno ${c.min_length} caratteri)`,
  literal_error: () => "valore non ammesso",
  enum: () => "valore non ammesso",
  extra_forbidden: () => "campo non riconosciuto",
  missing: () => "manca un valore",
}

function issueText(issue: Issue): string {
  if (issue.type === "value_error" || issue.type === "assertion_error")
    return (issue.msg ?? "").replace(/^(Value|Assertion) error,\s*/i, "") // messaggi già in italiano
  const known = issue.type ? ISSUES[issue.type] : undefined
  return `Valore non valido: ${known ? known(issue.ctx ?? {}) : "controlla il campo"}`
}

function fromDetail(detail: Detail): string | null {
  if (typeof detail === "string" && detail) return detail
  if (Array.isArray(detail) && detail.length)
    return (
      [...new Set(detail.map((d) => (d.type ? issueText(d) : (d.msg ?? ""))))]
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
