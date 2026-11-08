import { useMutation, useQueryClient } from "@tanstack/react-query"

import { ProfilesService } from "@/client"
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
    <label className="ml-auto flex items-center gap-2 text-sm">
      <span className="text-muted-foreground">Profilo</span>
      <select
        aria-label="Profilo attivo"
        className="h-9 rounded-md border bg-background px-2"
        value={active?.id ?? ""}
        onChange={(e) => {
          if (e.target.value === "__new__") {
            const name = window.prompt("Nome del nuovo profilo")
            if (name?.trim()) create.mutate(name.trim())
          } else {
            setActiveProfile(e.target.value)
          }
        }}
      >
        {profiles.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
        <option value="__new__">+ Nuovo profilo…</option>
      </select>
    </label>
  )
}
