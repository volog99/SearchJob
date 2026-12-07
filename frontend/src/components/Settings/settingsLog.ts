// Registro delle modifiche (F51): righe, parole per il «prima → dopo» e l'Annulla di ogni voce.
import type { QueryClient } from "@tanstack/react-query"
import { toast } from "sonner"

import { SettingsChangesService } from "@/client"
import { serverDate } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { FIELDS } from "./settingsFields"

export type ChangeStatus = "annullabile" | "annullata" | "bloccata"

export type ChangeRow = {
  id: string
  at: string
  section: string
  key: string
  sub: string | null
  before: unknown
  after: unknown
  who: string
  status: ChangeStatus
}

export type LevelRow = {
  key: string
  label: string
  hint: string
  group: string
  sign: "+" | "−" | "tetto"
  points: [number, number, number, number]
  default: number
}

export const LEVEL_WORDS = ["Non conta", "Poco", "Conta", "Molto"]
export const LEVELS_KEY = [K.appSettings, "levels"]
export const CHANGES_KEY = [K.appSettings, "changes"]

export const fetchLevels = () =>
  SettingsChangesService.levelsCatalog().then((r) => r.data as LevelRow[])

export const fetchChanges = (section?: string) =>
  SettingsChangesService.listChanges({
    query: section ? { section } : undefined,
  }).then((r) => r.data as ChangeRow[])

/** Nome della voce: un criterio (`w.km`) o un campo dell'indice delle Impostazioni. */
export function labelOfKey(
  key: string,
  sub: string | null,
  levels: LevelRow[] | undefined,
): string {
  if (sub) return levels?.find((l) => l.key === sub)?.label ?? sub
  return FIELDS.find((f) => f.key === key)?.label ?? key
}

export function formatValue(
  key: string,
  sub: string | null,
  value: unknown,
): string {
  if (value === null || value === undefined) return "vuoto"
  if (typeof value === "boolean") return value ? "acceso" : "spento"
  if (key === "score_threshold") return `voto ${value}`
  if (sub && typeof value === "number")
    return LEVEL_WORDS[value] ?? String(value)
  if (typeof value === "object") return "modificato"
  return String(value).replace(".", ",")
}

export async function undoChange(
  id: string,
  queryClient: QueryClient,
): Promise<void> {
  try {
    await SettingsChangesService.undoChange({ path: { change_id: id } })
    queryClient.invalidateQueries({ queryKey: [K.appSettings] })
    toast.success("Modifica annullata")
  } catch (err) {
    toast.error(errorText(err, "Non si può annullare questa modifica."))
  }
}

/** Le voci appena salvate (ultimi 15 secondi) tra quelle inviate; l'orario del server senza fuso è UTC. */
export function freshChanges(
  rows: ChangeRow[],
  keys: string[],
  now: number,
): ChangeRow[] {
  const touched = new Set(keys)
  return rows.filter(
    (r) =>
      touched.has(r.key) &&
      r.status === "annullabile" &&
      serverDate(r.at).getTime() >= now - 15_000,
  )
}

/** Dopo un salvataggio riuscito: «Salvato: voce prima → dopo» con Annulla (un clic). */
export async function announceSaved(
  body: Record<string, unknown>,
  queryClient: QueryClient,
): Promise<void> {
  let rows: ChangeRow[] = []
  let levels: LevelRow[] | undefined
  try {
    ;[rows, levels] = await Promise.all([
      fetchChanges(),
      queryClient.fetchQuery({ queryKey: LEVELS_KEY, queryFn: fetchLevels }),
    ])
  } catch {
    return // il salvataggio è andato a buon fine: il toast è un di più
  }
  for (const r of freshChanges(rows, Object.keys(body), Date.now()).slice(
    0,
    3,
  )) {
    toast(
      `Salvato: ${labelOfKey(r.key, r.sub, levels)} ${formatValue(r.key, r.sub, r.before)} → ${formatValue(r.key, r.sub, r.after)}`,
      {
        duration: 8000,
        action: {
          label: "Annulla",
          onClick: () => undoChange(r.id, queryClient),
        },
      },
    )
  }
  queryClient.invalidateQueries({ queryKey: CHANGES_KEY })
}
