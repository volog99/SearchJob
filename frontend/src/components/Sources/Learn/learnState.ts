// «Impara un sito» (F56): logica pura della finestra (stati, domande, diario, sessione). Nessuna rete qui.
import type { LearnEventOut, LearnOut } from "@/client"
import type { BadgeTone } from "@/components/ui/badge"

export const FINAL_STATES = ["finita", "errore", "annullata"]
export const isFinal = (status: string): boolean =>
  FINAL_STATES.includes(status)

/** Attesa prima del prossimo controllo: 1,5 s con la finestra aperta, 15 s in sfondo, mai negli stati finali. */
export function nextDelay(status: string, windowOpen: boolean): number | null {
  if (isFinal(status)) return null
  return windowOpen ? 1500 : 15000
}

/** Unisce le righe del diario per numero: in ordine e mai doppie, anche se due risposte si accavallano. */
export function mergeEvents(
  prev: LearnEventOut[],
  next: LearnEventOut[],
): LearnEventOut[] {
  const byN = new Map<number, LearnEventOut>()
  for (const e of [...prev, ...next]) byN.set(e.n, e)
  return [...byN.values()].sort((a, b) => a.n - b.n)
}

export type Badge = { label: string; tone: BadgeTone; busy: boolean }

export function badgeOf(
  s: Pick<LearnOut, "status" | "needs_attention">,
): Badge {
  switch (s.status) {
    case "finita":
      return { label: "Istruzioni pronte", tone: "success", busy: false }
    case "errore":
      return { label: "Non riuscito", tone: "destructive", busy: false }
    case "annullata":
      return { label: "Annullato", tone: "neutral", busy: false }
    case "anteprima":
      return {
        label: "Ricetta pronta: controlla",
        tone: "warning",
        busy: false,
      }
    case "in_pausa":
      return { label: "In pausa", tone: "neutral", busy: false }
    case "avvio":
      return { label: "Sto partendo", tone: "info", busy: true }
    default:
      return s.needs_attention
        ? { label: "In attesa di te", tone: "warning", busy: false }
        : s.status === "lettura"
          ? { label: "Sto leggendo il sito", tone: "info", busy: true }
          : { label: "Sto aprendo l'accesso", tone: "info", busy: true }
  }
}

export type QuestionKind =
  | "none"
  | "login"
  | "captcha"
  | "vault"
  | "domain"
  | "cost"
  | "retry"
  | "other"

/** Che domanda è: il backend la manda come testo, qui si riconosce dall'inizio della frase. */
export function questionKind(
  question: string | null | undefined,
): QuestionKind {
  if (!question) return "none"
  const q = question.toLowerCase()
  if (q.startsWith("accedi al sito")) return "login"
  if (q.includes("captcha")) return "captcha"
  if (q.startsWith("la cassaforte è chiusa")) return "vault"
  if (q.startsWith("la pagina di accesso non è sul sito")) return "domain"
  if (q.startsWith("imparare la lettura costa")) return "cost"
  if (q.startsWith("non vedo l'accesso")) return "retry"
  return "other"
}

/** L'indirizzo intero della domanda sul dominio diverso: mai abbreviato, con la query se c'è. */
export function fullAddress(question: string | null | undefined): string {
  // la frase può chiudersi con un punto, un punto di domanda o una parentesi: non fanno parte dell'indirizzo
  return (
    /https?:\/\/\S+/i
      .exec(question ?? "")?.[0]
      .replace(/[.,;:!?)\]»”'…]+$/u, "") ?? ""
  )
}

export type Answer = {
  answer: "fatto" | "si" | "no" | "riprova"
  label: string
  primary?: boolean
}

/** I pulsanti di risposta per tipo di domanda. «Annulla» c'è sempre, a parte. Nessun pulsante risolve un CAPTCHA. */
export function answersFor(kind: QuestionKind, address: string): Answer[] {
  switch (kind) {
    case "login":
      return [{ answer: "fatto", label: "Ho fatto l'accesso", primary: true }]
    case "captcha":
      return [{ answer: "fatto", label: "L'ho risolto, riprendi" }]
    case "domain":
      return [
        ...(/^https:\/\//i.test(address)
          ? [
              {
                answer: "si" as const,
                label: "Sì, apri questo indirizzo",
                primary: true,
              },
            ]
          : []),
        { answer: "no", label: "No, annulla" },
      ]
    case "cost":
      return [
        { answer: "si", label: "Sì, impara", primary: true },
        { answer: "no", label: "No" },
      ]
    case "retry":
      return [{ answer: "riprova", label: "Riprova", primary: true }]
    default:
      return []
  }
}

const SHORT = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
})

/** «Accesso» di una fonte imparata: scadenza, «finché non chiudi la sessione» o «da rifare». */
export function sessionText(
  s: Pick<LearnOut, "session_saved" | "session_expires">,
): string {
  if (!s.session_saved) return "Accesso da rifare"
  if (!s.session_expires)
    return "sessione salvata, valida finché non chiudi la sessione"
  return `sessione salvata, valida fino al ${SHORT.format(new Date(s.session_expires)).replace(".", "")}`
}

export type RowSummary = { label: string; tone: BadgeTone; button: string }

/** Cosa dice la riga della fonte mentre si impara (null = niente da dire: fonte ferma o finita). */
export function rowSummary(
  s: Pick<LearnOut, "status" | "needs_attention" | "can_resume">,
): RowSummary | null {
  if (isFinal(s.status)) return null
  if (s.status === "anteprima")
    return { label: "Da confermare", tone: "warning", button: "Apri" }
  if (s.status === "in_pausa")
    return s.needs_attention
      ? {
          label: "In attesa di te",
          tone: "warning",
          button: "Rispondi e riprendi",
        }
      : {
          label: "In pausa",
          tone: "neutral",
          button: s.can_resume ? "Riprendi" : "Apri",
        }
  if (s.needs_attention)
    return {
      label: "In attesa di te",
      tone: "warning",
      button: "Rispondi e riprendi",
    }
  return { label: "Sto imparando", tone: "info", button: "Apri" }
}

type Sel = { css?: string; attr?: string } | null | undefined
export type RecipeView = {
  render?: string
  list_item?: string
  fields?: Record<string, Sel>
  pagination?: { next?: string; max_pages?: number } | null
  login?: { url?: string; logged_in?: string | null } | null
}

const FIELD_LABEL: [string, string][] = [
  ["title", "Titolo"],
  ["url", "Link all'annuncio"],
  ["company", "Azienda"],
  ["location", "Luogo"],
  ["date", "Data"],
  ["salary", "Stipendio"],
]

export type RecipeLine = { label: string; text: string; css: string }

/** Le istruzioni imparate in parole: cosa ha trovato e cosa no. Il selettore (`css`) è per «Dettagli tecnici». */
export function recipeLines(
  recipe: RecipeView | null | undefined,
): RecipeLine[] {
  if (!recipe) return []
  const out: RecipeLine[] = []
  if (recipe.login?.url)
    out.push({
      label: "Accesso",
      text: recipe.login.logged_in
        ? "Lo riconosco da un elemento che compare solo dopo l'accesso."
        : "Aspetto che tu abbia fatto l'accesso nella finestra.",
      css: recipe.login.logged_in ?? "",
    })
  out.push({
    label: "Elenco",
    text: `Ogni annuncio dell'elenco è un blocco della pagina${recipe.render === "browser" ? " (la leggo con il browser)" : ""}.`,
    css: recipe.list_item ?? "",
  })
  for (const [key, label] of FIELD_LABEL) {
    const sel = recipe.fields?.[key]
    if (sel?.css || key === "title" || key === "url")
      out.push({
        label,
        text: sel?.css ? "Trovato nella pagina." : "Non trovato.",
        css: sel?.css ?? "",
      })
  }
  if (recipe.pagination?.next)
    out.push({
      label: "Pagine",
      text: `Seguo il pulsante «pagina successiva», fino a ${recipe.pagination.max_pages ?? 3} pagine.`,
      css: recipe.pagination.next,
    })
  return out
}

/** La riga «Accesso: …» di una fonte con accesso: la sessione salvata, o «Accesso da rifare». */
export function accessLine(
  s: Pick<LearnOut, "session_saved" | "session_expires">,
): string {
  return s.session_saved ? `Accesso: ${sessionText(s)}` : sessionText(s)
}
