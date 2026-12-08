// Indice statico delle Impostazioni (spec Selezione rapida §8): sezioni, gruppi e campi.
// Serve a disegnare le sezioni e alla ricerca. I campi stanno in `fields/`, un file per sezione; qui
// l'indice unico, nello stesso ordine. Un test del backend controlla che ogni campo di AppSettings abbia
// il suo posto (`backend/tests/settings/test_sections.py`).

import { AI_FIELDS } from "./fields/ai"
import { AVANZATE_FIELDS } from "./fields/avanzate"
import type { FieldDef } from "./fields/builders"
import { CALENDARIO_FIELDS } from "./fields/calendario"
import { CANDIDATURE_FIELDS } from "./fields/candidature"
import { GENERALE_FIELDS } from "./fields/generale"
import { NOTIFICHE_FIELDS } from "./fields/notifiche"
import { REGISTRO_FIELDS } from "./fields/registro"
import { RICERCA_FIELDS } from "./fields/ricerca"
import { SICUREZZA_FIELDS } from "./fields/sicurezza"
import { SISTEMA_FIELDS } from "./fields/sistema"
import { VALUTAZIONE_FIELDS } from "./fields/valutazione"
import type { SectionId } from "./settingsSectionList"

export type { FieldDef, FieldKind } from "./fields/builders"
export {
  SECTIONS,
  type Section,
  type SectionId,
  sectionOf,
} from "./settingsSectionList"

export const FIELDS: FieldDef[] = [
  ...GENERALE_FIELDS,
  ...RICERCA_FIELDS,
  ...VALUTAZIONE_FIELDS,
  ...CANDIDATURE_FIELDS,
  ...CALENDARIO_FIELDS,
  ...NOTIFICHE_FIELDS,
  ...AI_FIELDS,
  ...SICUREZZA_FIELDS,
  ...SISTEMA_FIELDS,
  ...REGISTRO_FIELDS,
  ...AVANZATE_FIELDS,
]

export const fieldsOf = (section: SectionId, group: string) =>
  FIELDS.filter((f) => f.section === section && f.group === group)

/** Ricerca nelle impostazioni: nome, spiegazione e parole chiave, senza accenti né maiuscole. */
const fold = (text: string) =>
  text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()

export function searchFields(query: string): FieldDef[] {
  const words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return []
  return FIELDS.filter((f) => {
    const text = fold(
      [f.label, f.help, f.group, ...(f.keywords ?? [])].join(" "),
    )
    return words.every((w) => text.includes(w))
  }).slice(0, 12)
}

export const fieldAnchor = (key: string) => `campo-${key}`
