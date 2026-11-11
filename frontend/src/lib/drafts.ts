// Bozze che non perdono testo (F2, F3, F13).

/** Rilettura dal server: la bozza segue il server solo se non è stata modificata. */
export function keepDraft<T>(
  draft: T,
  before: T,
  after: T,
  equal: (a: T, b: T) => boolean = Object.is,
): T {
  return equal(draft, before) ? after : draft
}

/** Contatore di revisione: una modifica fatta durante un salvataggio resta da salvare. */
export function createRevision() {
  let edits = 0
  let saved = 0
  return {
    touch: () => {
      edits += 1
    },
    dirty: () => edits !== saved,
    /** Inizio del salvataggio: la revisione che il salvataggio conferma. */
    begin: () => edits,
    done: (rev: number) => {
      saved = Math.max(saved, rev)
    },
  }
}
