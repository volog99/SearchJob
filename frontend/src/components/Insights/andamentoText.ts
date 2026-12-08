// Parole e segni della scheda «Andamento».

export function delta(current: number, previous: number): string {
  const d = current - previous
  if (d === 0) return "= 0"
  return d > 0 ? `↑ +${d}` : `↓ −${-d}`
}

export const STEP_LABELS: Record<string, string> = {
  trovati: "Annunci trovati",
  analizzati: "Analizzati",
  candidati: "Candidature inviate",
  risposte: "Risposte",
  colloqui: "Colloqui",
  offerte: "Offerte",
}

export const STOP_LABELS: Record<string, string> = {
  captcha: "Controllo «non sono un robot»",
  accesso: "Il sito chiede l'accesso",
  domanda_senza_risposta: "Domanda senza risposta",
  azienda_preferita: "Azienda preferita: aspetta il tuo sì",
  selezionatore: "Fermata dal Selezionatore",
  esito_incerto: "Esito dell'invio incerto",
  truffa: "Sospetta truffa",
  fedelta: "Testo non fedele al profilo",
  limite: "Limite raggiunto",
  senza_canale: "Manca il modo di inviare",
  portale_bloccato: "Portale che non accetta invii automatici",
  cassaforte: "Cassaforte chiusa",
  ai_non_disponibile: "AI non disponibile",
  annuncio_sparito: "Annuncio non più disponibile",
  documento_identita: "Chiede un documento d'identità",
  azienda_esclusa: "Azienda esclusa",
  errore: "Errore",
  altro: "Altro",
}
