import FirstChoiceCard from "./FirstChoiceCard"
import { KeysSummary, useKeys } from "./KeysSection"
import KeysUnreadable from "./KeysUnreadable"
import { amount } from "./keysFormat"
import LocalExtractorGuide from "./LocalExtractorGuide"
import RolesSection from "./RolesSection"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { useAppSettings } from "./useAppSettings"

function MonthSpend({ admin }: { admin: boolean }) {
  const keys = useKeys(admin).data ?? []
  if (!admin) return null // la spesa viene da /keys, che è dell'amministratore
  const total = keys
    .filter((k) => k.kind === "ai")
    .reduce((sum, k) => sum + (k.usage.month.cost_eur ?? 0), 0)
  return (
    <p className="text-sm">
      Spesa AI di questo mese: <strong>{amount(total, "EUR")}</strong>
    </p>
  )
}

export default function AiSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  return (
    <>
      <KeysUnreadable admin={admin} />
      {admin && <FirstChoiceCard />}
      <SettingsGroup section="ai" group="Chiavi AI" admin={admin}>
        <KeysSummary only="ai" admin={admin} />
      </SettingsGroup>
      <SettingsGroup section="ai" group="Modello locale" admin={admin}>
        <LocalExtractorGuide admin={admin} />
      </SettingsGroup>
      <SettingsGroup section="ai" group="Ruoli" admin={admin}>
        <RolesSection />
      </SettingsGroup>
      <SettingsGroup
        section="ai"
        group="Spesa"
        admin={admin}
        data={data}
        save={save}
      >
        <MonthSpend admin={admin} />
      </SettingsGroup>
      {admin && <ResetDefaults section="ai" />}
    </>
  )
}
