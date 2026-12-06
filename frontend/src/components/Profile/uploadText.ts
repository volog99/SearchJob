// Testi dell'avviso di caricamento, col plurale giusto.
export function uploadedMessage(count: number, withSummary: boolean): string {
  const done = `${count} ${count === 1 ? "documento caricato" : "documenti caricati"}`
  return withSummary
    ? `${done}: alla fine dell'analisi vedrai i dati trovati`
    : done
}
