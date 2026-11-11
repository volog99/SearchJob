import { useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { ProfilesService } from "@/client"
import { PROFILES_KEY } from "@/lib/queryKeys"

const KEY = "searchjob.activeProfile"
const EVENT = "searchjob:profile"

function readStored(): string | null {
  try {
    return localStorage.getItem(KEY)
  } catch {
    return null
  }
}

export function setActiveProfile(id: string) {
  try {
    localStorage.setItem(KEY, id)
  } catch {
    /* archiviazione non disponibile: resta il profilo corrente */
  }
  window.dispatchEvent(new Event(EVENT))
}

export default function useActiveProfile() {
  const [stored, setStored] = useState(readStored)
  useEffect(() => {
    const update = () => setStored(readStored())
    window.addEventListener(EVENT, update)
    return () => window.removeEventListener(EVENT, update)
  }, [])
  const profiles = useQuery({
    queryKey: PROFILES_KEY,
    queryFn: () => ProfilesService.listProfiles().then((r) => r.data),
  })
  const list = profiles.data ?? []
  const active = list.find((p) => p.id === stored) ?? list[0] ?? null
  return {
    profiles: list,
    active,
    isLoading: profiles.isLoading,
    isError: profiles.isError,
  }
}
