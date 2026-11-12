// Schermo della cassaforte chiusa (spec 2026-11-10 §4): non è un errore. Lucchetto, «Cassaforte chiusa», campo
// password e «Apri»; in attesa «Apro…», con la password sbagliata «Password non corretta».
import { Lock } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"

export default function LockScreen({
  onUnlock,
  pending = false,
  error = false,
  message,
}: {
  onUnlock: (password: string) => void
  pending?: boolean
  error?: boolean
  /** Testo al posto di «Password non corretta» (es. troppi tentativi: quanto aspettare). */
  message?: string
}) {
  const [password, setPassword] = useState("")
  return (
    <div
      className="mx-auto mt-10 flex w-full max-w-sm flex-col items-center gap-4 text-center animate-rise"
      data-testid="cassaforte-chiusa"
    >
      <span className="bg-surface-2 text-muted-foreground flex size-12 items-center justify-center rounded-[10px] border">
        <Lock className="size-5" aria-hidden="true" />
      </span>
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">
          Cassaforte chiusa
        </h1>
        <p className="text-foreground-secondary text-sm">
          Inserisci la master password un'ultima volta: da qui in poi la
          cassaforte si apre da sola, legata al tuo account del computer.
        </p>
      </div>
      <form
        className="flex w-full flex-col gap-3 text-left"
        onSubmit={(e) => {
          e.preventDefault()
          onUnlock(password)
        }}
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="master">Master password</Label>
          <PasswordInput
            id="master"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={error || undefined}
            aria-describedby={error ? "master-errore" : undefined}
          />
          {error && (
            <p id="master-errore" className="text-destructive text-[13px]">
              {message ?? "Password non corretta"}
            </p>
          )}
        </div>
        <Button
          type="submit"
          className="w-full"
          disabled={password.length < 8 || pending}
          pending={pending}
          pendingLabel="Apro…"
        >
          Apri
        </Button>
      </form>
    </div>
  )
}
