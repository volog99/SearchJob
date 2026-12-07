import { Link } from "@tanstack/react-router"

import AiSection from "./AiSection"
import ApplicationsSection from "./ApplicationsSection"
import AssistantSection from "./AssistantSection"
import GeneralSection from "./GeneralSection"
import JobSearchSection from "./JobSearchSection"
import MovedToLinks from "./MovedToLinks"
import NotificationsSection from "./NotificationsSection"
import RegistroSection from "./RegistroSection"
import SecuritySection from "./SecuritySection"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults, SectionHeader } from "./SettingsUi"
import SystemSection from "./SystemSection"
import { fieldAnchor, type SectionId } from "./settingsFields"
import ValutazioneSection from "./ValutazioneSection"

function AdvancedSection({ admin }: { admin: boolean }) {
  return (
    <>
      <SettingsGroup section="avanzate" group="Assistente" admin={admin}>
        {admin ? (
          <AssistantSection />
        ) : (
          <p className="text-sm text-muted-foreground">
            La modalità sviluppatore la attiva l'amministratore.
          </p>
        )}
      </SettingsGroup>
      <SettingsGroup section="avanzate" group="Connettori" admin={admin}>
        <div id={fieldAnchor("connettori")}>
          <MovedToLinks what="Servizi, strumenti AI e plugin" />
        </div>
      </SettingsGroup>
      {admin && (
        <SettingsGroup section="avanzate" group="Utenti" admin={admin}>
          <p className="text-sm">
            Aggiungi, modifica o disattiva gli utenti in{" "}
            <Link to="/admin" search={{ tab: "utenti" }} className="underline">
              Admin
            </Link>
            .
          </p>
        </SettingsGroup>
      )}
      {admin && <ResetDefaults section="avanzate" />}
    </>
  )
}

function Body({
  id,
  admin,
  service,
}: {
  id: SectionId
  admin: boolean
  service?: string
}) {
  switch (id) {
    case "generale":
      return <GeneralSection admin={admin} />
    case "sicurezza":
      return <SecuritySection admin={admin} />
    case "ai":
      return <AiSection admin={admin} />
    case "sistema":
      return <SystemSection admin={admin} service={service} />
    case "ricerca":
      return <JobSearchSection admin={admin} />
    case "candidature":
      return <ApplicationsSection admin={admin} />
    case "valutazione":
      return <ValutazioneSection admin={admin} />
    case "registro":
      return <RegistroSection admin={admin} />
    case "notifiche":
      return <NotificationsSection admin={admin} />
    case "avanzate":
      return <AdvancedSection admin={admin} />
  }
}

/** Una sezione delle Impostazioni: titolo, descrizione e i suoi gruppi. */
export default function SettingsSection({
  id,
  admin,
  service,
}: {
  id: SectionId
  admin: boolean
  service?: string
}) {
  return (
    <div className="flex flex-col gap-4" data-section={id}>
      <SectionHeader id={id} admin={admin} />
      <Body id={id} admin={admin} service={service} />
    </div>
  )
}
