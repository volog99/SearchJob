// Campi della sezione «Intelligenza artificiale» delle Impostazioni (indice in ../settingsFields.ts).

import { c, type FieldDef, n } from "./builders"

export const AI_FIELDS: FieldDef[] = [
  c(
    "chiavi_ai",
    "ai",
    "Chiavi AI",
    "Chiavi dei provider AI",
    "Riepilogo delle chiavi collegate, con saldo e uso del mese.",
    ["provider", "anthropic", "openai", "gemini", "ollama", "openrouter"],
  ),
  c(
    "modello_locale_estrattore",
    "ai",
    "Modello locale",
    "Modello locale per leggere gli annunci (NuExtract)",
    "Come installarlo con Ollama e verificarlo; l'app non scarica nulla da sola.",
    ["nuextract", "ollama", "estrattore", "scheda video", "locale"],
  ),
  c(
    "livello_ai",
    "ai",
    "Ruoli",
    "Livello di qualità",
    "Economico, bilanciato o massima qualità.",
    ["economico", "bilanciato", "qualità", "modello"],
  ),
  c(
    "ruoli_ai",
    "ai",
    "Ruoli",
    "Ruoli e modelli",
    "Quale modello usa ogni ruolo dell'AI.",
    ["valutatore", "redattore", "modello"],
  ),
  n(
    "system_search_monthly_cap_eur",
    "ai",
    "Spesa",
    "Tetto mensile di «Cerca con il sistema» (€)",
    "Vuoto = 1 €. Le ricerche negli elenchi del PC sono sempre gratis.",
    1,
    { max: 100, step: 0.5, keywords: ["tetto", "spesa", "budget"] },
  ),
  n(
    "auto_ai_monthly_cap_eur",
    "ai",
    "Spesa",
    "Tetto mensile dell'AI automatica (€)",
    "Quanto può spendere al mese l'AI che lavora da sola (es. la lettera aggiornata dopo un documento). Superato il tetto, chiede prima.",
    2,
    {
      max: 100,
      step: 0.5,
      keywords: ["tetto", "spesa", "lettera", "automatica"],
    },
  ),
]
