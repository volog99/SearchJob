// Schemi dei moduli di accesso fuori dai file di rotta: nel file di rotta zod finirebbe nel bundle
// d'ingresso (le chiamate a z.object restano anche se il componente è diviso) (P2).
import { z } from "zod"

export const recoverSchema = z.object({
  email: z.email({ message: "Indirizzo email non valido" }),
})
export type RecoverForm = z.infer<typeof recoverSchema>

export const resetSchema = z
  .object({
    new_password: z
      .string()
      .min(1, { message: "La password è obbligatoria" })
      .min(8, { message: "La password deve avere almeno 8 caratteri" }),
    confirm_password: z.string().min(1, { message: "Conferma la password" }),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Le password non coincidono",
    path: ["confirm_password"],
  })
export type ResetForm = z.infer<typeof resetSchema>

export const signupSchema = z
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
export type SignupForm = z.infer<typeof signupSchema>
