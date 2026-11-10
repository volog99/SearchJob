import { Link } from "@tanstack/react-router"

import AiSection from "./AiSection"
import ApplicationsSection from "./ApplicationsSection"
import AssistantSection from "./AssistantSection"
import GeneralSection from "./GeneralSection"
import JobSearchSection from "./JobSearchSection"
import KeysSection from "./KeysSection"
import MovedToLinks from "./MovedToLinks"
import NotificationsSection from "./NotificationsSection"
import SecuritySection from "./SecuritySection"
import { SettingsGroup } from "./SettingsGroup"
import { ResetDefaults, SectionHeader } from "./SettingsUi"
import { fieldAnchor, type SectionId } from "./settingsFields"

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
      {admin && (
        <SettingsGroup section="avanzate" group="Utenti" admin={admin}>
          <p className="text-sm">
            Aggiungi, modifica o disattiva gli utenti in{" "}
            <Link to="/admin" className="underline">
              Utenti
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
    case "chiavi":
      return admin ? (
        <div id={fieldAnchor("chiavi_api")}>
          <KeysSection service={service} />
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          Le chiavi API le gestisce l'amministratore.
        </p>
      )
    case "ricerca":
      return <JobSearchSection admin={admin} />
    case "candidature":
      return <ApplicationsSection admin={admin} />
    case "connettori":
      return (
        <div id={fieldAnchor("connettori")}>
          <MovedToLinks what="Servizi, strumenti AI e plugin" />
        </div>
      )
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
