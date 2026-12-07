import ChangePassword from "@/components/UserSettings/ChangePassword"
import DeleteAccount from "@/components/UserSettings/DeleteAccount"
import UserInformation from "@/components/UserSettings/UserInformation"
import useMultiUser from "@/hooks/useMultiUser"
import CloudLog from "./CloudLog"
import { SettingsGroup } from "./SettingsGroup"
import { useAppSettings } from "./useAppSettings"
import VaultBox from "./VaultBox"

export default function SecuritySection({ admin }: { admin: boolean }) {
  const multiUser = useMultiUser()
  const { data, save } = useAppSettings()
  return (
    <>
      {admin && (
        <SettingsGroup
          section="sicurezza"
          group="Utenti"
          admin={admin}
          data={data}
          save={save}
        />
      )}
      <SettingsGroup section="sicurezza" group="Account" admin={admin} box>
        <UserInformation />
      </SettingsGroup>
      {multiUser && ( // utente unico: niente password da cambiare (spec 2026-11-12)
        <SettingsGroup section="sicurezza" group="Password" admin={admin} box>
          <ChangePassword />
        </SettingsGroup>
      )}
      <SettingsGroup section="sicurezza" group="Cassaforte" admin={admin}>
        <VaultBox admin={admin} />
      </SettingsGroup>
      <SettingsGroup section="sicurezza" group="Privacy" admin={admin}>
        <p className="text-sm">
          Prima di andare a un'AI nel cloud, nomi, contatti e indirizzi vengono
          sostituiti da segnaposto.
        </p>
      </SettingsGroup>
      <SettingsGroup
        section="sicurezza"
        group="Documenti d'identità"
        admin={admin}
      >
        <p className="text-sm">
          Un documento d'identità va a un'AI nel cloud solo se lo confermi tu,
          ogni volta, e non si allega mai a un messaggio senza il tuo sì. Con
          un'AI sul tuo PC non esce nulla.
        </p>
      </SettingsGroup>
      <SettingsGroup section="sicurezza" group="Cosa esce dal PC" admin={admin}>
        <CloudLog />
      </SettingsGroup>
      {!admin && multiUser && (
        <SettingsGroup
          section="sicurezza"
          group="Elimina account"
          admin={admin}
          box
        >
          <DeleteAccount />
        </SettingsGroup>
      )}
    </>
  )
}
