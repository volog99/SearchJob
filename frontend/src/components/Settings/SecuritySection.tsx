import { useMutation, useQueryClient } from "@tanstack/react-query"

import { VaultService } from "@/client"
import { useVaultStatus } from "@/components/Common/VaultGate"
import ChangePassword from "@/components/UserSettings/ChangePassword"
import DeleteAccount from "@/components/UserSettings/DeleteAccount"
import UserInformation from "@/components/UserSettings/UserInformation"
import { Button } from "@/components/ui/button"
import useMultiUser from "@/hooks/useMultiUser"
import { K } from "@/lib/queryKeys"
import CloudLog from "./CloudLog"
import { SettingsGroup } from "./SettingsGroup"
import { useAppSettings } from "./useAppSettings"

function Vault({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const status = useVaultStatus().data
  const lock = useMutation({
    mutationFn: () => VaultService.lock(),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.vault] }),
  })
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <span>
        {!status
          ? "…"
          : !status.initialized
            ? "Non ancora creata."
            : status.unlocked
              ? "Sbloccata: chiavi e documenti sono leggibili dall'app."
              : "Bloccata."}
      </span>
      {admin && status?.unlocked && (
        <Button
          disabled={lock.isPending}
          variant="outline"
          size="sm"
          onClick={() => lock.mutate()}
        >
          Blocca ora
        </Button>
      )}
    </div>
  )
}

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
      <SettingsGroup section="sicurezza" group="Account" admin={admin}>
        <UserInformation />
      </SettingsGroup>
      {multiUser && ( // utente unico: niente password da cambiare (spec 2026-11-12)
        <SettingsGroup section="sicurezza" group="Password" admin={admin}>
          <ChangePassword />
        </SettingsGroup>
      )}
      <SettingsGroup section="sicurezza" group="Cassaforte" admin={admin}>
        <Vault admin={admin} />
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
        >
          <DeleteAccount />
        </SettingsGroup>
      )}
    </>
  )
}
