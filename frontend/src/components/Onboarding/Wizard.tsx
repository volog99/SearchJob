import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useState } from "react"

import { ProfilesService, VaultService } from "@/client"
import DropZone from "@/components/Profile/DropZone"
import ProvidersSection from "@/components/Settings/ProvidersSection"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"
import { setActiveProfile } from "@/hooks/useActiveProfile"

const STEPS = ["Master password", "Provider AI", "Profilo", "Curriculum"]

export default function Wizard() {
  const [step, setStep] = useState(0)
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [name, setName] = useState("")
  const [profileId, setProfileId] = useState<string | null>(null)
  const queryClient = useQueryClient()
  const next = () => setStep((s) => s + 1)
  const navigate = useNavigate()
  const finish = () => {
    queryClient.setQueryData(["vault"], { initialized: true, unlocked: true })
    queryClient.invalidateQueries({ queryKey: ["profiles"] })
    navigate({ to: "/profilo" }) // il nuovo utente completa la scheda nel Profilo
  }
  const setup = useMutation({
    mutationFn: () => VaultService.setup({ body: { password } }),
    onSuccess: next,
  })
  const create = useMutation({
    mutationFn: () =>
      ProfilesService.createProfile({ body: { name: name.trim() } }),
    onSuccess: (res) => {
      if (res.data.id) {
        setActiveProfile(res.data.id)
        setProfileId(res.data.id)
      }
      next()
    },
  })

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-bold">Benvenuto in SearchJob</h1>
        <p className="text-muted-foreground">
          Passo {step + 1} di {STEPS.length}: {STEPS[step]}
        </p>
      </div>
      {step === 0 && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            setup.mutate()
          }}
        >
          <p className="text-sm">
            Scegli una master password: protegge documenti, chiavi API e
            password. Non si può recuperare, conservala bene.
          </p>
          <Label htmlFor="mp1">Master password (almeno 8 caratteri)</Label>
          <PasswordInput
            id="mp1"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <Label htmlFor="mp2">Ripeti la master password</Label>
          <PasswordInput
            id="mp2"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
          <Button
            type="submit"
            disabled={
              password.length < 8 || password !== confirm || setup.isPending
            }
          >
            Continua
          </Button>
        </form>
      )}
      {step === 1 && (
        <div className="flex flex-col gap-3">
          <ProvidersSection />
          <div className="flex gap-2">
            <Button onClick={next}>Continua</Button>
            <Button variant="ghost" onClick={next}>
              Salta
            </Button>
          </div>
        </div>
      )}
      {step === 2 && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            create.mutate()
          }}
        >
          <Label htmlFor="pname">Nome e cognome</Label>
          <Input
            id="pname"
            placeholder="Es. Marco Bianchi"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Button type="submit" disabled={!name.trim() || create.isPending}>
            Crea profilo
          </Button>
        </form>
      )}
      {step === 3 && profileId && (
        <div className="flex flex-col gap-3">
          <DropZone profileId={profileId} />
          <div className="flex gap-2">
            <Button onClick={finish}>Fine</Button>
            <Button variant="ghost" onClick={finish}>
              Salta
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
