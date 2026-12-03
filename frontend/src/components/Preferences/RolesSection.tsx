// Preferenze: ruoli che interessano e ruoli esclusi.
import type { Preferences } from "@/client"
import { ListField, listOf } from "@/components/Preferences/PrefsFields"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

export default function RolesSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Ruoli</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 [&>*]:min-w-0">
        <ListField
          id="rw"
          label="Ruoli che mi interessano"
          type="ruoli"
          systemSearch
          value={listOf(prefs, "roles_wanted")}
          onChange={(v) => set({ roles_wanted: v })}
        />
        <ListField
          id="rx"
          label="Ruoli che NON mi interessano"
          type="ruoli"
          systemSearch
          hint="Gli annunci per questi ruoli non verranno mai proposti."
          value={listOf(prefs, "roles_excluded")}
          onChange={(v) => set({ roles_excluded: v })}
        />
      </CardContent>
    </Card>
  )
}
