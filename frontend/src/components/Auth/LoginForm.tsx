// Modulo di accesso (grafica 2026-11-10 §6): errore del server in linea, «Accedi» con attesa «Accedo…».
import { zodResolver } from "@hookform/resolvers/zod"
import { Link as RouterLink } from "@tanstack/react-router"
import { AlertCircle } from "lucide-react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import type { Body_login_login_access_token as AccessToken } from "@/client"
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

const formSchema = z.object({
  username: z.email({ message: "Indirizzo email non valido" }),
  password: z
    .string()
    .min(1, { message: "La password è obbligatoria" })
    .min(8, { message: "La password deve avere almeno 8 caratteri" }),
}) satisfies z.ZodType<AccessToken>

export type LoginData = z.infer<typeof formSchema>

export default function LoginForm({
  pending,
  error,
  onSubmit,
}: {
  pending: boolean
  /** messaggio già in italiano (es. «Email o password errati») */
  error?: string
  onSubmit: (data: LoginData) => void
}) {
  const form = useForm<LoginData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: { username: "", password: "" },
  })

  return (
    <Form {...form}>
      <form
        onSubmit={form.handleSubmit((data) => {
          if (!pending) onSubmit(data)
        })}
        className="flex flex-col gap-5"
        noValidate
      >
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border-l-[3px] border-destructive bg-destructive-soft px-3 py-2 text-sm text-destructive"
          >
            <AlertCircle className="mt-0.5 size-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        <FormField
          control={form.control}
          name="username"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Email</FormLabel>
              <FormControl>
                <Input
                  data-testid="email-input"
                  placeholder="nome@esempio.it"
                  type="email"
                  autoComplete="username"
                  {...field}
                />
              </FormControl>
              <FormMessage className="text-xs" />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="password"
          render={({ field }) => (
            <FormItem>
              <div className="flex items-center">
                <FormLabel>Password</FormLabel>
                <RouterLink
                  to="/recover-password"
                  className="ml-auto text-sm text-foreground-secondary underline-offset-4 hover:underline touch:py-2.5"
                >
                  Password dimenticata?
                </RouterLink>
              </div>
              <FormControl>
                <PasswordInput
                  data-testid="password-input"
                  placeholder="Password"
                  autoComplete="current-password"
                  {...field}
                />
              </FormControl>
              <FormMessage className="text-xs" />
            </FormItem>
          )}
        />
        <Button
          type="submit"
          className="w-full"
          pending={pending}
          pendingLabel="Accedo…"
        >
          Accedi
        </Button>
      </form>
    </Form>
  )
}
