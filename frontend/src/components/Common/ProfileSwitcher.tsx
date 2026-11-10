import { useMutation, useQueryClient } from "@tanstack/react-query"

import { ProfilesService } from "@/client"
import { ProfileSelect } from "@/components/Common/ProfileSelect"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"

export default function ProfileSwitcher() {
  const { profiles, active } = useActiveProfile()
  const queryClient = useQueryClient()
  const create = useMutation({
    mutationFn: (name: string) =>
      ProfilesService.createProfile({ body: { name } }),
    onSuccess: (res) => {
      if (res.data.id) setActiveProfile(res.data.id)
      queryClient.invalidateQueries({ queryKey: ["profiles"] })
    },
  })
  if (profiles.length === 0) return null
  return (
    <ProfileSelect
      profiles={profiles}
      activeId={active?.id ?? ""}
      onChange={(value) => {
        if (value === "__new__") {
          const name = window.prompt("Nome del nuovo profilo")
          if (name?.trim()) create.mutate(name.trim())
        } else {
          setActiveProfile(value)
        }
      }}
    />
  )
}
