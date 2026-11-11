import { zodResolver } from "@hookform/resolvers/zod"
import {
  createFileRoute,
  Link as RouterLink,
  redirect,
} from "@tanstack/react-router"
import { useForm } from "react-hook-form"
import { z } from "zod"
import { AuthHeading, AuthLayout } from "@/components/Common/AuthLayout"
import { Button } from "@/components/ui/button"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { PasswordInput } from "@/components/ui/password-input"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"
import { useSignupOpen } from "@/hooks/useSignupOpen"

const formSchema = z
  .object({
    email: z.email({ message: "Indirizzo email non valido" }),
    full_name: z.string().min(1, { message: "Il nome è obbligatorio" }),
    password: z
      .string()
      .min(1, { message: "La password è obbligatoria" })
      .min(8, { message: "La password deve avere almeno 8 caratteri" }),
    confirm_password: z.string().min(1, { message: "Conferma la password" }),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Le password non coincidono",
    path: ["confirm_password"],
  })

type FormData = z.infer<typeof formSchema>

export const Route = createFileRoute("/signup")({
  component: SignUp,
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
        title: "Registrazione - SearchJob",
      },
    ],
  }),
})

function SignUp() {
  const { signUpMutation } = useAuth()
  const { data: signupOpen } = useSignupOpen()
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      email: "",
      full_name: "",
      password: "",
      confirm_password: "",
    },
  })

  const onSubmit = (data: FormData) => {
    if (signUpMutation.isPending) return

    // exclude confirm_password from submission data
    const { confirm_password: _confirm_password, ...submitData } = data
    signUpMutation.mutate(submitData)
  }

  if (signupOpen === false)
    return (
      <AuthLayout>
        <AuthHeading
          title="La registrazione è chiusa"
          lead="Chiedi all'amministratore di SearchJob di crearti un utente dalla pagina Utenti."
        />
        <RouterLink
          to="/login"
          className="text-center text-sm underline underline-offset-4"
        >
          Torna all'accesso
        </RouterLink>
      </AuthLayout>
    )

  return (
    <AuthLayout>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-6"
        >
          <AuthHeading
            title="Crea il tuo account"
            lead="Un account per tenere al sicuro profili e candidature."
          />

          <div className="grid gap-4">
            <FormField
              control={form.control}
              name="full_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Nome e cognome</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="full-name-input"
                      placeholder="Mario Rossi"
                      type="text"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="email"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Email</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="email-input"
                      placeholder="nome@esempio.it"
                      type="email"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Password</FormLabel>
                  <FormControl>
                    <PasswordInput
                      data-testid="password-input"
                      placeholder="Password"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="confirm_password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Conferma password</FormLabel>
                  <FormControl>
                    <PasswordInput
                      data-testid="confirm-password-input"
                      placeholder="Conferma password"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <Button
              type="submit"
              className="w-full"
              pendingLabel="Registro…"
              pending={signUpMutation.isPending}
            >
              Registrati
            </Button>
          </div>

          <div className="text-center text-sm text-foreground-secondary">
            Hai già un account?{" "}
            <RouterLink
              to="/login"
              className="text-foreground underline underline-offset-4"
            >
              Accedi
            </RouterLink>
          </div>
        </form>
      </Form>
    </AuthLayout>
  )
}
