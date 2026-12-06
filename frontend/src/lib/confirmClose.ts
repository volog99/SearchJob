// «Chiedi prima di chiudere»: il browser chiede conferma prima di chiudere la scheda. Spento di serie, per browser.
const KEY = "searchjob:chiedi-prima-di-chiudere"

export function askBeforeClose(): boolean {
  try {
    return localStorage.getItem(KEY) === "si"
  } catch {
    return false
  }
}

export function setAskBeforeClose(on: boolean) {
  try {
    if (on) localStorage.setItem(KEY, "si")
    else localStorage.removeItem(KEY)
  } catch {
    // archivio del browser non disponibile: resta spento
  }
}

export function confirmCloseHandler(e: BeforeUnloadEvent) {
  if (askBeforeClose()) e.preventDefault()
}
