// Modalità «più utenti» (spec 2026-11-12): spenta = una persona sola, senza password né pagine degli account.
import { useQuery } from "@tanstack/react-query"

import { AppSettingsService } from "@/client"
import { K } from "@/lib/queryKeys"

/** Vero solo se «Più utenti e accesso con password» è acceso; in attesa dei dati vale falso (niente lampi). */
export default function useMultiUser(): boolean {
  const { data } = useQuery({
    queryKey: [K.appSettings], // stessa chiave di useAppSettings: una sola lettura
    queryFn: () => AppSettingsService.readAppSettings().then((r) => r.data),
  })
  return Boolean(data?.multi_user)
}
