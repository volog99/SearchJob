// Pagina dell'offerta (R8b): le voci per «Se vuoi chiedere di più», le risposte pronte e l'email da aprire nel
// programma di posta. Tutto si calcola dai dati già salvati: ogni voce dice da dove viene, niente è inventato.
import type { Market, OfferColumn, ReferencePay } from "@/client"

const euro = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 })

export type Point = { text: string; source: string }

/** Punti su cui si può chiedere di più, ognuno con la sua fonte. Vuoto se i dati non ne mostrano. */
export function askMore(
  c: Pick<OfferColumn, "ccnl" | "ccnl_status" | "commute" | "details">,
  market: Pick<Market, "position" | "median" | "enough"> | null | undefined,
): Point[] {
  const out: Point[] = []
  if (c.ccnl_status === "sotto")
    out.push({
      text: `Lo stipendio è sotto il minimo del contratto (${c.ccnl})`,
      source: "tabella ufficiale del contratto",
    })
  if (market?.enough && market.position === "sotto" && market.median)
    out.push({
      text: `Sei sotto la metà degli annunci simili, che è ${euro.format(market.median)} € netti al mese`,
      source: "annunci raccolti da SearchJob",
    })
  const cost = c.commute?.monthly_cost
  if (cost != null && cost >= 50)
    out.push({
      text: `Il tragitto costa circa ${euro.format(cost)} € al mese: puoi chiedere un rimborso o orari che lo riducano`,
      source: "tragitto calcolato da SearchJob",
    })
  const benefits = (c.details?.benefit as unknown[] | undefined) ?? []
  if (benefits.length === 0)
    out.push({
      text: "Nessun benefit scritto: puoi chiedere buoni pasto o welfare",
      source: "dati dell'offerta",
    })
  const trial = c.details?.prova_giorni as number | null | undefined
  if (trial != null && trial > 60)
    out.push({
      text: `Periodo di prova lungo (${trial} giorni): puoi chiedere di accorciarlo`,
      source: "dati dell'offerta",
    })
  return out
}

export const REPLIES = [
  ["acc", "Accetto"],
  ["tem", "Chiedo tempo"],
  ["tra", "Vorrei trattare"],
  ["no", "Declino"],
] as const
export type ReplyKind = (typeof REPLIES)[number][0]

/** Testo di partenza: modificabile, senza dati sull'utente che non ci sono. `until` è la data scelta per «Chiedo tempo». */
export function replyText(
  kind: ReplyKind,
  company: string | null,
  title: string | null,
  points: Point[],
  until?: string,
): string {
  const role = title ? ` per il posto di ${title}` : ""
  const who = company ? ` di ${company}` : ""
  const body = {
    acc: `vi ringrazio per l'offerta${who}${role}. La accetto volentieri.\n\nResto in attesa delle indicazioni per la firma del contratto.`,
    tem: `vi ringrazio per l'offerta${who}${role}. Ho bisogno di un po' di tempo per valutarla bene: posso rispondervi${until ? ` entro il ${until}` : " entro qualche giorno"}?`,
    tra: `vi ringrazio per l'offerta${who}${role}, che mi interessa. Prima di accettare vorrei parlare di alcuni punti${
      points.length ? `:\n${points.map((p) => `- ${p.text}`).join("\n")}` : "."
    }\n\nSono disponibile a sentirci quando preferite.`,
    no: `vi ringrazio per l'offerta${who}${role}. Dopo averla valutata ho deciso di non accettarla. Vi auguro buon lavoro.`,
  }[kind]
  return `Buongiorno,\n\n${body}\n\nCordiali saluti`
}

/** Link `mailto:` con oggetto e testo già scritti: l'email la apre il programma di posta, la invia l'utente. */
export function mailtoLink(to: string, subject: string, body: string): string {
  return `mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`
}

/** Media Eurostat: gruppo, lordo annuo e netto stimato su una riga. */
export function referenceLine(r: ReferencePay): string {
  const net =
    r.net_month != null
      ? ` · netto stimato ${euro.format(r.net_month)} € al mese`
      : ""
  return `Media Eurostat, ${r.label}: ${euro.format(r.gross_year)} € lordi l'anno${net}`
}

/** La nota piccola sotto: da dove viene il gruppo, che il netto è nostro, quanto è vecchio il dato (anno una volta). */
export function referenceNote(source: string | null | undefined): string {
  const from =
    source === "scelto" ? "Gruppo scelto da te" : "Gruppo dedotto dal titolo"
  return `${from}. Italia 2022, tredicesima compresa, non rivalutato; imprese con almeno 10 addetti, esclusa la pubblica amministrazione. Il netto è una stima di SearchJob in 13 mensilità: Eurostat non ne risponde.`
}

/** La RAL dell'offerta contro la media annua; `null` se la RAL non si conosce. */
export function referenceCompare(
  r: ReferencePay,
  ral: number | null | undefined,
): string | null {
  if (!ral) return null
  const diff = Math.round((ral / r.gross_year - 1) * 100)
  const where =
    Math.abs(diff) <= 5
      ? "in linea con la media"
      : `il ${Math.abs(diff)}% ${diff < 0 ? "sotto" : "sopra"} la media`
  return `La RAL dell'offerta (${euro.format(ral)} €) è ${where}.`
}

/** Dove cade l'offerta tra il minimo e il massimo del mercato, da 0 a 100; null se non si può dire. */
export function marketPosition(
  m: Pick<Market, "low" | "high" | "offer_net" | "enough">,
): number | null {
  if (!m.enough || m.low == null || m.high == null || m.offer_net == null)
    return null
  if (m.high <= m.low) return 50
  return Math.max(
    0,
    Math.min(100, ((m.offer_net - m.low) / (m.high - m.low)) * 100),
  )
}

/** La frase sotto la barra: con pochi annunci dice che non bastano, mai una cifra inventata. */
export function marketSentence(m: Market, company: string | null): string {
  const who = company ?? "L'offerta"
  if (!m.enough)
    return m.count === 0
      ? "Non ho ancora annunci simili con lo stipendio scritto: non posso dire come sta l'offerta."
      : `Ho solo ${m.count} annunci simili con lo stipendio scritto: non bastano per un confronto serio.`
  if (m.offer_net == null)
    return `La metà degli annunci è sotto ${euro.format(m.median ?? 0)} € netti al mese. Scrivi la RAL dell'offerta per vedere dove cade.`
  const where = {
    sotto: "sotto la metà degli annunci",
    "in linea": "in linea con la metà degli annunci",
    sopra: "sopra la metà degli annunci",
  }[m.position ?? "in linea"]
  return `${who} offre circa ${euro.format(m.offer_net)} € netti al mese: ${where}, che è ${euro.format(m.median ?? 0)} €. Non è una statistica ufficiale, sono solo gli annunci che ho letto.`
}
