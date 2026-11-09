// Testo d'errore dalle risposte del backend (`detail` stringa o elenco di errori di validazione).
export function errorText(e: unknown): string {
  const d = (e as { body?: { detail?: string | { msg: string }[] } })?.body
    ?.detail
  if (!d) return "Operazione non riuscita"
  return typeof d === "string" ? d : d.map((x) => x.msg).join("; ")
}
