// Righe del confronto offerte (spec Confronto offerte §2): valore e origine per ogni colonna.
import type { OfferColumn } from "@/client"
import { formatDate } from "@/lib/dates"

const euro = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 })
const money = (v: number | null | undefined) =>
  v == null ? "—" : `${euro.format(v)} €`

export type Row = {
  key: string
  label: string
  value: (c: OfferColumn) => string
  origin?: string // campo di `details` di cui mostrare l'origine
}

const d = (c: OfferColumn, k: string) => c.details?.[k] as unknown

export const ROWS: Row[] = [
  {
    key: "contratto",
    label: "Contratto",
    origin: "contratto",
    value: (c) =>
      [
        d(c, "contratto"),
        d(c, "durata_mesi") ? `${d(c, "durata_mesi")} mesi` : "",
      ]
        .filter(Boolean)
        .join(", ") || "—",
  },
  {
    key: "prova_giorni",
    label: "Periodo di prova",
    origin: "prova_giorni",
    value: (c) =>
      d(c, "prova_giorni") != null ? `${d(c, "prova_giorni")} giorni` : "—",
  },
  {
    key: "orario",
    label: "Orario",
    origin: "orario",
    value: (c) => (d(c, "orario") as string) || "—",
  },
  {
    key: "ral",
    label: "RAL",
    origin: "ral",
    value: (c) => money(d(c, "ral") as number),
  },
  {
    key: "net_month",
    label: "Netto mensile",
    value: (c) =>
      c.net_month == null
        ? "—"
        : `${money(c.net_month)} (${money(c.net_year)} l'anno)`,
  },
  {
    key: "ccnl",
    label: "CCNL e livello",
    value: (c) =>
      c.ccnl + (c.ccnl_status ? ` · ${c.ccnl_status} il minimo` : ""),
  },
  {
    key: "welfare",
    label: "Welfare e benefit",
    value: (c) => {
      const b =
        (d(c, "benefit") as { nome?: string; valore_mese?: number }[]) ?? []
      return b.length
        ? b
            .map(
              (x) =>
                `${x.nome}${x.valore_mese ? ` ${euro.format(x.valore_mese)} €/mese` : ""}`,
            )
            .join(", ")
        : "—"
    },
  },
  {
    key: "minutes",
    label: "Tragitto",
    value: (c) =>
      c.commute?.remote
        ? "da remoto"
        : c.commute?.minutes != null
          ? `${c.commute.minutes} min${c.commute.km != null ? ` · ${euro.format(c.commute.km)} km` : ""}${c.commute.estimate ? " (stima)" : ""}`
          : "—",
  },
  {
    key: "commute_cost",
    label: "Costo del tragitto",
    value: (c) =>
      c.commute?.monthly_cost == null
        ? "—"
        : `circa ${money(c.commute.monthly_cost)}/mese`,
  },
  { key: "real_net", label: "Netto reale", value: (c) => money(c.real_net) },
  {
    key: "scadenza",
    label: "Rispondere entro",
    origin: "scadenza_risposta",
    value: (c) => {
      const s = d(c, "scadenza_risposta") as string | null
      if (!s) return "—"
      const it = formatDate(s)
      return c.expired ? `scaduta il ${it}` : it
    },
  },
]
