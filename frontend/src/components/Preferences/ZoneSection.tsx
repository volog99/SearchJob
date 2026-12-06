// Preferenze: dove si vive e dove si vuole lavorare (zona, raggio, in sede / ibrido / da remoto). Un posto solo per
// ogni dato: i campi del lavoro da remoto sono in `RemoteSection`, il tragitto in `CommuteSection`.
import type { Preferences } from "@/client"
import ZonePicker from "@/components/Common/ZonePicker"
import { WorkModes } from "@/components/Preferences/WorkPlaceSection"
import { typedNumber } from "@/components/Settings/numberInput"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"

export default function ZoneSection({
  prefs,
  set,
}: {
  prefs: Preferences
  set: (patch: Partial<Preferences>) => void
}) {
  return (
    <Card data-testid="dove-si-lavora">
      <CardHeader>
        <CardTitle>Zona e dove lavori</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 [&>*]:min-w-0">
        <WorkModes prefs={prefs} set={set} />
        <div className="flex flex-col gap-1">
          <Label htmlFor="zona">Zona (comune)</Label>
          <div className="flex gap-2">
            <div className="flex-1">
              <ZonePicker
                id="zona"
                value={prefs.zone}
                onChange={(zone) => set({ zone })}
              />
            </div>
            {prefs.zone && (
              <Button
                variant="ghost"
                onClick={() => set({ zone: null, radius_km: null })}
              >
                Togli
              </Button>
            )}
          </div>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="raggio">Raggio</Label>
          <select
            id="raggio"
            className="h-9 rounded-md border bg-background px-2"
            value={prefs.radius_km ?? ""}
            disabled={!prefs.zone}
            title={prefs.zone ? undefined : "Scegli prima una zona"}
            onChange={(e) =>
              set({ radius_km: typedNumber(e.target.value, prefs.radius_km) })
            }
          >
            <option value="">Ovunque</option>
            <option value="10">+ 10 km</option>
            <option value="30">+ 30 km</option>
            <option value="50">+ 50 km</option>
          </select>
        </div>
      </CardContent>
    </Card>
  )
}
