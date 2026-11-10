// Il modulo aperto nella scheda: Dati personali, Disponibilità o una voce di un elenco (spec 2026-11-10 §1).
import BasicsForm from "./BasicsForm"
import SectionItemForm from "./SectionItemForm"
import type { EditTarget } from "./sheetFields"

type Sheet = Record<string, unknown> & {
  basics?: Record<string, unknown>
  disponibilita?: string
}

export default function SheetEditor({
  target,
  sheet,
  profileId,
  profileName,
  onClose,
}: {
  target: EditTarget | null
  sheet: Sheet
  profileId: string
  profileName?: string
  onClose: () => void
}) {
  if (!target) return null
  if (target.kind !== "item")
    return (
      <BasicsForm
        kind={target.kind}
        sheet={sheet}
        profileId={profileId}
        profileName={profileName}
        onClose={onClose}
      />
    )
  const items = (sheet[target.section] as Record<string, unknown>[]) ?? []
  const item = target.index === undefined ? undefined : items[target.index]
  return (
    <SectionItemForm
      profileId={profileId}
      section={target.section}
      index={item ? target.index : undefined}
      item={item}
      onClose={onClose}
    />
  )
}
