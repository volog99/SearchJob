import { useState } from "react"

import ManageProfilesDialog from "@/components/Common/ManageProfilesDialog"
import { ProfileSelect } from "@/components/Common/ProfileSelect"
import { MANAGE } from "@/components/Common/profileManage"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"

export default function ProfileSwitcher() {
  const { profiles, active } = useActiveProfile()
  const [managing, setManaging] = useState(false)
  if (profiles.length === 0) return null
  return (
    <>
      <ProfileSelect
        profiles={profiles}
        activeId={active?.id ?? ""}
        onChange={(value) => {
          // il selettore è controllato: scegliendo «Gestisci profili…» resta sul profilo attivo
          if (value === MANAGE) setManaging(true)
          else setActiveProfile(value)
        }}
      />
      <ManageProfilesDialog
        open={managing}
        onOpenChange={setManaging}
        profiles={profiles}
        activeId={active?.id}
      />
    </>
  )
}
