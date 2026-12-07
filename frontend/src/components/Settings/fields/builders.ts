// Tipi e costruttori dei campi delle Impostazioni, condivisi dai file di ogni sezione.

import type { SectionId } from "../settingsSectionList"

export type FieldKind = "number" | "switch" | "select" | "custom"

export type FieldDef = {
  key: string
  section: SectionId
  group: string
  label: string
  help: string
  kind: FieldKind
  advanced?: boolean // nel riquadro «Avanzate» chiuso
  required?: boolean // un campo numerico non si lascia vuoto (voto minimo e tetto di «Da solo»)
  recommended?: number | boolean | string | null
  min?: number
  max?: number
  step?: number
  options?: [string, string][]
  presets?: number[] // numeri usati spesso: tendina con questi valori più «Altro…»
  keywords?: string[]
}

export const n = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  recommended: number | null,
  extra: Partial<FieldDef> = {},
): FieldDef => ({
  key,
  section,
  group,
  label,
  help,
  kind: "number",
  recommended,
  min: 0,
  ...extra,
})

export const s = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  recommended: boolean,
  extra: Partial<FieldDef> = {},
): FieldDef => ({
  key,
  section,
  group,
  label,
  help,
  kind: "switch",
  recommended,
  ...extra,
})

export const c = (
  key: string,
  section: SectionId,
  group: string,
  label: string,
  help: string,
  keywords: string[] = [],
): FieldDef => ({ key, section, group, label, help, kind: "custom", keywords })
