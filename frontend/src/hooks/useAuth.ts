import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"

import {
  type Body_login_login_access_token as AccessToken,
  LoginService,
  type UserPublic,
  type UserRegister,
  UsersService,
} from "@/client"
import { cancelWaits } from "@/lib/cancel"
import { adoptDateFormat } from "@/lib/dateFormat"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import useCustomToast from "./useCustomToast"

const isLoggedIn = () => {
  return localStorage.getItem("access_token") !== null
}

/** Utente unico (spec 2026-11-12): il token arriva senza password. Falso se è acceso «più utenti» (404). */
export async function autoLogin(): Promise<boolean> {
  try {
    const r = await LoginService.loginAuto()
    localStorage.setItem("access_token", r.data.access_token)
    return true
  } catch {
    return false
  }
}

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()

  const { data: user } = useQuery<UserPublic | null, Error>({
    queryKey: [K.currentUser],
    queryFn: async () => {
      const me = (await UsersService.readUserMe()).data
      adoptDateFormat(me.date_format) // il formato delle date è dell'utente: vale in ogni browser
      return me
    },
    enabled: isLoggedIn(),
  })

  const signUpMutation = useMutation({
    mutationFn: (data: UserRegister) =>
      UsersService.registerUser({ body: data }),
    onSuccess: () => {
      navigate({ to: "/login" })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: [K.users] })
    },
  })

  const login = async (data: AccessToken) => {
    const response = await LoginService.loginAccessToken({
      body: data,
    })
    localStorage.setItem("access_token", response.data.access_token)
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    meta: { errorToast: false }, // l'errore si legge nella pagina di accesso
  })

  const logout = () => {
    localStorage.removeItem("access_token")
    cancelWaits() // attese e letture in corso si fermano
    queryClient.clear() // i dati dell'utente uscito non restano in memoria (F14)
    navigate({ to: "/login" })
  }

  return {
    signUpMutation,
    loginMutation,
    logout,
    user,
  }
}

export { isLoggedIn }
export default useAuth
