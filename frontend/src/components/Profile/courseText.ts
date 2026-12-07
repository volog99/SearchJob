// Testi delle cifre di un corso: ciò che non è scritto da nessuna parte è «non indicato».
import type { CourseItem } from "@/client"

const MODES: Record<string, string> = {
  online: "online",
  presenza: "in presenza",
  misto: "online e in presenza",
}

const number = (n: number) => new Intl.NumberFormat("it-IT").format(n)

export function priceLabel(c: Pick<CourseItem, "free" | "price_eur">) {
  if (c.free) return "gratuito/finanziato"
  return c.price_eur == null
    ? "prezzo non indicato"
    : `${number(c.price_eur)} €`
}

export function courseFacts(
  c: Pick<CourseItem, "hours" | "mode" | "place" | "certificate">,
) {
  const where = [c.mode ? MODES[c.mode] : null, c.place].filter(Boolean)
  return [
    c.hours == null ? "durata non indicata" : `${number(c.hours)} ore`,
    where.length ? where.join(", ") : "modalità non indicata",
    c.certificate ? `titolo: ${c.certificate}` : null,
  ]
    .filter(Boolean)
    .join(" · ")
}

/** Tetto di spesa scritto dall'utente: vuoto = nessun tetto, un valore non valido non si salva. */
export function parseBudget(text: string): number | null | undefined {
  if (!text.trim()) return null
  const value = Number(text.replace(",", "."))
  return Number.isFinite(value) && value >= 0 ? value : undefined
}
