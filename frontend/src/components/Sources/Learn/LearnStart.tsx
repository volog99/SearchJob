// Prima di cominciare: il costo, e se il sito chiede di accedere l'indirizzo della pagina di accesso (facoltativo).
import { useState } from "react"

import AiCost from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { Learning } from "./useSiteLearning"

export default function LearnStart({
  learning,
  initialLogin,
  label,
  onLogin,
}: {
  learning: Learning
  initialLogin: string
  label: string
  onLogin: (url: string) => void // la dialog ricorda l'indirizzo per un nuovo tentativo
}) {
  const [login, setLogin] = useState(initialLogin)
  const bad = login.trim() !== "" && !/^https?:\/\//i.test(login.trim())
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (bad) return
        onLogin(login.trim())
        learning.start({ login_url: login.trim() || null, confirmed: true })
      }}
    >
      <p className="text-sm">
        Imparo come leggere questo sito, una volta sola. Poi le letture sono
        senza AI.
      </p>
      <p className="text-sm text-muted-foreground">
        Premendo «{label}» accetti la spesa. <AiCost aiRole="cacciatore" />
      </p>
      <div className="flex flex-col gap-1">
        <Label htmlFor="learn-login">
          Il sito chiede di accedere? Incolla la pagina di accesso (facoltativo)
        </Label>
        <Input
          id="learn-login"
          placeholder="https://…"
          value={login}
          aria-invalid={bad}
          aria-describedby="learn-login-help"
          onChange={(e) => setLogin(e.target.value)}
        />
        <p
          id="learn-login-help"
          className={`text-xs ${bad ? "text-destructive" : "text-muted-foreground"}`}
        >
          {bad
            ? "Deve iniziare con http:// o https://."
            : "Vuoto = sito pubblico. La password la scrivi tu nella finestra del browser: non la leggo e non va mai all'AI."}
        </p>
      </div>
      <div>
        <Button type="submit" disabled={learning.busy || bad}>
          {label}
        </Button>
      </div>
    </form>
  )
}
