import { Link } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import LimitsSection from "@/components/Sources/LimitsSection"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import AffinityModelCard from "./AffinityModelCard"
import { KeysSummary } from "./KeysSection"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

function RoutingUrl({
  value,
  disabled,
  onSave,
}: {
  value: string
  disabled: boolean
  onSave: (v: string) => void
}) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor="routing-url">Server dei percorsi (OSRM)</Label>
      <Input
        id="routing-url"
        placeholder="https://routing.openstreetmap.de"
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => text !== value && onSave(text)}
      />
      <span className="text-xs text-muted-foreground">
        Vuoto = server pubblico gratuito di OpenStreetMap (FOSSGIS). Si inviano
        solo le coordinate dei comuni.
      </span>
    </div>
  )
}

export default function JobSearchSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  const group = (name: string) => ({
    section: "ricerca" as const,
    group: name,
    admin,
    data,
    save,
  })
  return (
    <>
      <SettingsGroup {...group("Fonti")}>
        <p className="text-sm">
          Le fonti del profilo attivo (accese, spente, da configurare) si
          gestiscono in{" "}
          <Link to="/annunci" className="underline">
            Annunci
          </Link>
          .
        </p>
        <KeysSummary only="servizio" admin={admin} />
      </SettingsGroup>
      <SettingsGroup {...group("Valutazione")} />
      <SettingsGroup {...group("Frequenze")} />
      <SettingsGroup {...group("Regole di lettura")}>
        <LimitsSection />
        <Link
          to="/annunci"
          className="inline-flex items-center self-start text-sm text-primary underline touch:min-h-10 touch:py-2.5"
        >
          Gestisci le fonti (pagina Annunci › Fonti)
        </Link>
      </SettingsGroup>
      <SettingsGroup {...group("Affinità in locale")}>
        <AffinityModelCard />
      </SettingsGroup>
      <SettingsGroup {...group("Aziende")} />
      <SettingsGroup {...group("Annunci affidabili")} />
      <SettingsGroup {...group("Tragitto")}>
        <RoutingUrl
          value={(data?.routing_url as string | null) ?? ""}
          disabled={!admin}
          onSave={(v) => save({ routing_url: v.trim() || null })}
        />
      </SettingsGroup>
      {admin && <ResetDefaults section="ricerca" />}
    </>
  )
}
