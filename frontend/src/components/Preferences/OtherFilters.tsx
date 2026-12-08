// Preferenze: «Altri filtri» (settori, aziende, agenzie, data, requisiti, categorie protette).

import { Link } from "@tanstack/react-router"
import type { Preferences } from "@/client"
import PresetInput from "@/components/Common/PresetInput"
import PreferredCompanies from "@/components/Companies/PreferredCompanies"
import { ListField, listOf } from "@/components/Preferences/PrefsFields"
import ProtectedCategory from "@/components/Profile/ProtectedCategory"
import { typedNumber } from "@/components/Settings/numberInput"
import { Label } from "@/components/ui/label"

export default function OtherFilters({
  prefs,
  set,
  profileId,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
  profileId: string
}) {
  return (
    <details className="rounded-xl border p-4">
      <summary className="cursor-pointer font-semibold">Altri filtri</summary>
      <div className="mt-4 flex flex-col gap-4 [&>*]:min-w-0">
        <ListField
          id="sw"
          label="Settori preferiti"
          type="settori"
          value={listOf(prefs, "sectors_wanted")}
          onChange={(v) => set({ sectors_wanted: v })}
        />
        <ListField
          id="sx"
          label="Settori esclusi"
          type="settori"
          value={listOf(prefs, "sectors_excluded")}
          onChange={(v) => set({ sectors_excluded: v })}
        />
        <ListField
          id="cx"
          label="Aziende escluse"
          type={null}
          value={listOf(prefs, "companies_excluded")}
          onChange={(v) => set({ companies_excluded: v })}
        />
        <PreferredCompanies profileId={profileId} />
        <ListField
          id="ax"
          label="Agenzie escluse"
          hint="Scegli dal catalogo o scrivi il nome: gli annunci di queste agenzie vengono scartati."
          type="agenzie"
          value={listOf(prefs, "agencies_excluded")}
          onChange={(v) => set({ agencies_excluded: v })}
        />
        <div className="flex flex-col gap-1">
          <Label htmlFor="pub">Pubblicati negli ultimi giorni</Label>
          <PresetInput
            id="pub"
            inputMode="numeric"
            placeholder="giorni"
            value={String(prefs.published_within_days ?? "")}
            presets={[
              { value: "", label: "Qualsiasi" },
              ...[1, 3, 7, 14, 30].map((d) => ({
                value: String(d),
                label: d === 1 ? "Ultimo giorno" : `Ultimi ${d} giorni`,
              })),
            ]}
            onChange={(v) =>
              set({
                published_within_days: typedNumber(
                  v,
                  prefs.published_within_days,
                ),
              })
            }
          />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={prefs.exclude_missing_requirements ?? false}
            onChange={(e) =>
              set({ exclude_missing_requirements: e.target.checked })
            }
          />
          Escludi annunci che richiedono patenti o titoli che non ho
        </label>
        <ProtectedCategory profileId={profileId} />
        <p className="text-sm text-muted-foreground">
          Il Supporto Formazione e Lavoro (promemoria SIISL) è in{" "}
          <Link to="/obblighi" className="text-primary underline">
            Obblighi
          </Link>
          .
        </p>
      </div>
    </details>
  )
}
