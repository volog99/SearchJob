import { Link } from "@tanstack/react-router"

import LimitsSection from "@/components/Sources/LimitsSection"
import { KeysSummary } from "./KeysSection"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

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
      </SettingsGroup>
      <SettingsGroup {...group("Aziende")} />
      <SettingsGroup {...group("Annunci affidabili")} />
      {admin && <ResetDefaults section="ricerca" />}
    </>
  )
}
