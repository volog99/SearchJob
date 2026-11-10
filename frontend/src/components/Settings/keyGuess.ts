// Tipo di chiave dal prefisso (spec Verifica chiavi §5). Solo un suggerimento: la verifica vera è del servizio.
// Prefissi dalle regole di gitleaks (MIT): i più specifici prima di «sk-».

/** Toglie spazi, a capo e virgolette ai lati (copia e incolla da email o documenti). */
export function cleanKey(value: string): string {
  return value
    .trim()
    .replace(/^["'`]+|["'`]+$/g, "")
    .trim()
}

const RULES: [RegExp, string[]][] = [
  [/^sk-ant-/, ["anthropic"]],
  [/^sk-or-/, ["openrouter"]],
  [/^sk-/, ["openai"]],
  [/^tvly-/, ["tavily"]],
  [/^AIza[\w-]{35}$/, ["gemini", "google_places"]],
]

/** Servizi a cui sembra appartenere la chiave (vuoto se il prefisso non dice nulla). */
export function guessServices(value: string): string[] {
  const key = cleanKey(value)
  return RULES.find(([re]) => re.test(key))?.[1] ?? []
}
