import { lazy, Suspense, useState } from "react"

import { ProfileSelect } from "@/components/Common/ProfileSelect"
import { MANAGE } from "@/components/Common/profileManage"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"

// il dialogo (con zod) si scarica solo quando si gestiscono i profili (P2)
const ManageProfilesDialog = lazy(
  () => import("@/components/Common/ManageProfilesDialog"),
)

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
      {managing && (
        <Suspense fallback={null}>
          <ManageProfilesDialog
            open={managing}
            onOpenChange={setManaging}
            profiles={profiles}
            activeId={active?.id}
          />
        </Suspense>
      )}
    </>
  )
}
