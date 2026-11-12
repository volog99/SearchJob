// Pulsante «Salva in SearchJob» per i preferiti (spec otto funzioni §2.2): apre la pagina /importa e, quando
// questa è pronta, le manda indirizzo, titolo, testo visibile e dati strutturati della pagina dell'annuncio.
// Il testo lo legge il browser dell'utente: funziona anche sui portali con accesso, senza scaricare nulla.
export const IMPORT_MESSAGE = "searchjob-import"
export const READY_MESSAGE = "searchjob-ready"
export const MAX_TEXT = 60_000

export type ImportPayload = {
  type: typeof IMPORT_MESSAGE
  url: string
  title: string
  text: string
  jsonld: string[]
}

/** Codice `javascript:` del pulsante, legato all'indirizzo di questo SearchJob (solo lui riceve i dati). */
export function bookmarkletCode(origin: string): string {
  const o = JSON.stringify(origin)
  const body =
    `(()=>{const o=${o};const w=window.open(o+"/importa","searchjob","width=520,height=640");` +
    `if(!w){alert("SearchJob: consenti le finestre popup per questo sito e riprova");return}` +
    `const d={type:"${IMPORT_MESSAGE}",url:location.href,title:document.title,` +
    `text:((document.body&&document.body.innerText)||"").slice(0,${MAX_TEXT}),` +
    `jsonld:Array.from(document.querySelectorAll('script[type="application/ld+json"]'))` +
    `.map(s=>(s.textContent||"").slice(0,100000)).slice(0,20)};` +
    `const h=e=>{if(e.source===w&&e.data==="${READY_MESSAGE}"){w.postMessage(d,o);removeEventListener("message",h)}};` +
    `addEventListener("message",h)})()`
  return `javascript:${encodeURIComponent(body)}`
}

/** Messaggio valido dal pulsante: tipo giusto e campi del tipo atteso (il resto si ignora). */
export function readPayload(data: unknown): ImportPayload | null {
  if (!data || typeof data !== "object") return null
  const d = data as Record<string, unknown>
  if (d.type !== IMPORT_MESSAGE || typeof d.url !== "string") return null
  const text = typeof d.text === "string" ? d.text.slice(0, MAX_TEXT) : ""
  const title = typeof d.title === "string" ? d.title.slice(0, 500) : ""
  const jsonld = Array.isArray(d.jsonld)
    ? d.jsonld.filter((x): x is string => typeof x === "string").slice(0, 20)
    : []
  return {
    type: IMPORT_MESSAGE,
    url: d.url.slice(0, 2000),
    title,
    text,
    jsonld,
  }
}
