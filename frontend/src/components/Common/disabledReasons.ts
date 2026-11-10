// Perché un pulsante è spento: le stesse condizioni del `disabled`, dette all'utente. `null` = attivo.

/** «Analizza annuncio»: serve il link o il testo. */
export const jobInputHint = (url: string, text: string) =>
  url || text.trim() ? null : "Incolla il link o il testo dell'annuncio."

/** «Prepara selezionate»: serve almeno un'azienda spuntata. */
export const prepareHint = (chosen: number) =>
  chosen > 0 ? null : "Spunta almeno un'azienda nella tabella."

/** «Aggiungi convocazione»: data e ora sono l'unico dato necessario. */
export const convocationHint = (at: string) =>
  at ? null : "Scegli prima data e ora."

/** «Salva account»: indirizzo e password per le app. */
export function mailAccountHint(address: string, password: string) {
  if (!address && !password)
    return "Scrivi l'indirizzo email e la password per le app."
  if (!address) return "Scrivi l'indirizzo email."
  if (!password) return "Scrivi la password per le app."
  return null
}

/** «Crea backup ora» (password) e «Ripristina» (password e file). */
export function backupHint(password: string, hasFile: boolean) {
  if (!password)
    return "Per il backup scrivi la master password; per ripristinare scegli anche il file .sjbak."
  if (!hasFile) return "Per ripristinare scegli il file di backup (.sjbak)."
  return null
}

/** «Applica» in /errori: serve il testo della regola e, se l'errore ha ruolo sconosciuto, un ruolo scelto. */
export function applyRuleHint(
  text: string,
  needsRole: boolean,
  role: string,
  roleCount: number,
) {
  if (!text.trim()) return "Scrivi la regola o premi «Proponi soluzione»."
  if (needsRole && !role)
    return roleCount > 0
      ? "Scegli il ruolo a cui applicare la regola."
      : "Non riesco a caricare l'elenco dei ruoli: ricarica la pagina."
  return null
}

/** Menu laterale durante la procedura guidata: spento finché la cassaforte non è pronta. */
export const menuLockHint = (vault: { initialized: boolean } | undefined) =>
  vault && !vault.initialized
    ? "Il menu si attiva alla fine della procedura guidata."
    : null

/** Interruttore di una fonte: spento e bloccato se manca la chiave API, con il motivo. */
export function sourceSwitch(s: {
  kind: string
  status: string
  key_missing?: string | null
}) {
  const reason = s.key_missing || null
  return {
    checked: s.status !== "disattiva" && !reason,
    disabled: s.kind === "manual" || s.status === "solo_email" || !!reason,
    reason,
  }
}
