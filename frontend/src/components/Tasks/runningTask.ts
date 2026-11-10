// Lavoro in background già avviato (anche da un'altra scheda): lo si ritrova nell'elenco delle attività.

/** Il primo lavoro di quel tipo ancora in coda o in corso, se c'è. */
export function runningTaskOf<T extends { kind: string; status: string }>(
  tasks: T[] | undefined,
  kind: string,
): T | undefined {
  return (tasks ?? []).find(
    (t) => t.kind === kind && (t.status === "queued" || t.status === "running"),
  )
}
