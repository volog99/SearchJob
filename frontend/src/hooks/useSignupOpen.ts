import { useQuery } from "@tanstack/react-query"

import { UsersService } from "@/client"

/** La registrazione è aperta? La decide l'amministratore nelle Impostazioni (di default è chiusa). */
export function useSignupOpen() {
  return useQuery({
    queryKey: ["signup-open"],
    queryFn: () => UsersService.signupOpen().then((r) => r.data.open),
    meta: { errorToast: false },
    staleTime: 60_000,
  })
}
