import { lazy, Suspense, useState } from "react"

import { ProfileSelect } from "@/components/Common/ProfileSelect"
import { MANAGE } from "@/components/Common/profileManage"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"
import { useIsMobile } from "@/hooks/useMobile"

// il dialogo (con zod) si scarica solo quando si gestiscono i profili (P2)
const ManageProfilesDialog = lazy(
  () => import("@/components/Common/ManageProfilesDialog"),
)

/** In fondo alla barra laterale; sul telefono, dove la barra è un cassetto chiuso, in testata (uno solo alla volta,
 * così l'etichetta «Profilo attivo» resta unica). */
export default function ProfileSwitcher({
  where = "sidebar",
}: {
  where?: "sidebar" | "header"
}) {
  const { profiles, active } = useActiveProfile()
  const [managing, setManaging] = useState(false)
  const phone = useIsMobile()
  if (profiles.length === 0 || phone !== (where === "header")) return null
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
