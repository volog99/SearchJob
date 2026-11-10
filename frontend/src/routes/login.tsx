import {
  createFileRoute,
  Link as RouterLink,
  redirect,
} from "@tanstack/react-router"

import LoginForm from "@/components/Auth/LoginForm"
import { AuthHeading, AuthLayout } from "@/components/Common/AuthLayout"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"
import { extractErrorMessage } from "@/utils"

export const Route = createFileRoute("/login")({
  component: Login,
  beforeLoad: async () => {
    if (isLoggedIn()) {
      throw redirect({
        to: "/",
      })
    }
  },
  head: () => ({
    meta: [
      {
        title: "Accedi - SearchJob",
      },
    ],
  }),
})

function Login() {
  const { loginMutation } = useAuth()
  const error = loginMutation.error
    ? extractErrorMessage(loginMutation.error)
    : undefined

  return (
    <AuthLayout>
      <AuthHeading
        title="Accesso a SearchJob"
        lead="Inserisci le credenziali per aprire la tua ricerca."
      />
      <LoginForm
        pending={loginMutation.isPending}
        error={error}
        onSubmit={(data) => loginMutation.mutate(data)}
      />
      <p className="text-center text-sm text-foreground-secondary">
        Non hai ancora un account?{" "}
        <RouterLink
          to="/signup"
          className="text-foreground underline underline-offset-4"
        >
          Registrati
        </RouterLink>
      </p>
    </AuthLayout>
  )
}
