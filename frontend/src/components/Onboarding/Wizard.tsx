import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"

import {
  AppSettingsService,
  ProfileDataService,
  ProfilesService,
  VaultService,
} from "@/client"
import ZonePicker from "@/components/Common/ZonePicker"
import {
  endOnboarding,
  startOnboarding,
} from "@/components/Onboarding/onboardingState"
import { wishesBody } from "@/components/Onboarding/wishes"
import DropZone from "@/components/Profile/DropZone"
import FirstChoiceCard, {
  firstChoiceQuery,
  pendingChoices,
} from "@/components/Settings/FirstChoiceCard"
import KeysSection from "@/components/Settings/KeysSection"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"
import { setActiveProfile } from "@/hooks/useActiveProfile"
import { K, PROFILES_KEY } from "@/lib/queryKeys"

// Passi in italiano semplice (spec Fase 10 §10.5); «choice» solo se c'è un'AI da scegliere (Provider AI liberi §6)
const STEPS = {
  vault: "Proteggi i tuoi dati",
  ai: "Collega l'AI",
  choice: "Con quale AI leggere foto e siti",
  profile: "Il tuo profilo",
  wishes: "Cosa cerchi e dove",
  cv: "Il tuo CV",
}
type StepId = keyof typeof STEPS

/** `vaultReady`: la cassaforte si è già aperta da sola (spec 2026-11-12), il passo della master password si salta. */
export default function Wizard({
  vaultReady = false,
}: {
  vaultReady?: boolean
}) {
  const [step, setStep] = useState<StepId>(vaultReady ? "ai" : "vault")
  const [withChoice, setWithChoice] = useState(false)
  const order: StepId[] = [
    ...(vaultReady ? [] : ["vault" as const]),
    "ai",
    ...(withChoice ? ["choice" as const] : []),
    "profile",
    "wishes",
    "cv",
  ]
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [name, setName] = useState("")
  const [profileId, setProfileId] = useState<string | null>(null)
  const [roles, setRoles] = useState("")
  const [zone, setZone] = useState<string | null>(null)
  const queryClient = useQueryClient()
  // F41: la via consigliata per l'AI, dalla memoria del PC; se non si legge, il passo resta com'è
  const advice = useQuery({
    queryKey: ["ai-advice"],
    queryFn: () => ProfilesService.aiAdvice().then((r) => r.data),
    enabled: step === "ai",
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  })
  const next = () => setStep((s) => order[order.indexOf(s) + 1] ?? s)
  // dopo «Collega l'AI»: il passo della scelta compare solo se c'è un modello collegato da scegliere
  // niente doppio clic mentre si legge la scelta da fare: blocco sincrono (regola 51) e pulsanti spenti
  const [checking, setChecking] = useState(false)
  const checkingRef = useRef(false)
  const afterAi = async () => {
    if (checkingRef.current) return
    checkingRef.current = true
    setChecking(true)
    const list = await queryClient
      .fetchQuery({ ...firstChoiceQuery, staleTime: 0 })
      .catch(() => [])
    const ask = pendingChoices(list).length > 0
    checkingRef.current = false
    setChecking(false)
    setWithChoice(ask)
    setStep(ask ? "choice" : "profile")
  }
  const navigate = useNavigate()
  useEffect(startOnboarding, []) // il giro resta a schermo fino a «Fine» (F5)
  const finish = () => {
    endOnboarding()
    // giro fatto: non si ripresenta (prima lo diceva la cassaforte creata con la password)
    queryClient.setQueryData([K.appSettings], (d: object | undefined) => ({
      ...d,
      onboarding_done: true,
    }))
    void AppSettingsService.putAppSettings({
      body: { onboarding_done: true },
    }).catch(() => {})
    queryClient.setQueryData([K.vault], { initialized: true, unlocked: true })
    queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
    navigate({ to: "/profilo" }) // il nuovo utente completa la scheda nel Profilo
  }
  const setup = useMutation({
    mutationFn: () => VaultService.setup({ body: { password } }),
    onSuccess: next,
  })
  const create = useMutation({
    mutationFn: () =>
      ProfilesService.createProfile({
        body: { name: name.trim(), full_name: name.trim() }, // così non compare «Mancano: nome»
      }),
    onSuccess: (res) => {
      if (res.data.id) {
        setActiveProfile(res.data.id)
        setProfileId(res.data.id)
      }
      next()
    },
  })

  const wishes = useMutation({
    mutationFn: () =>
      ProfileDataService.dataPutPreferences({
        path: { profile_id: profileId ?? "" },
        body: wishesBody(roles, zone),
      }),
    onSettled: next, // anche se il salvataggio non riesce: si completa dopo dalle Preferenze
  })

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-bold">Iniziamo con SearchJob</h1>
        <p className="text-muted-foreground">
          Passo {order.indexOf(step) + 1} di {order.length}: {STEPS[step]}
        </p>
      </div>
      {step === "vault" && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            setup.mutate()
          }}
        >
          <p className="text-sm">
            Scegli una password solo tua: chiude a chiave i tuoi documenti e le
            password dei servizi. Non si può recuperare: scrivila in un posto
            sicuro.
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
      {step === "ai" && (
        <div className="flex flex-col gap-3">
          <p className="text-sm">
            L'AI legge i documenti, valuta gli annunci e scrive le lettere.
            Incolla una chiave (es. Anthropic) o usa un modello sul tuo PC. Puoi
            farlo anche dopo.
          </p>
          {advice.data && (
            <p
              data-testid="consiglio-ai"
              className="rounded-md border-l-[3px] border-info pl-3 text-sm text-foreground-secondary"
            >
              {advice.data.text}
            </p>
          )}
          <KeysSection only="ai" />
          <div className="flex gap-2">
            <Button onClick={afterAi} disabled={checking}>
              Continua
            </Button>
            <Button variant="ghost" onClick={afterAi} disabled={checking}>
              Salta
            </Button>
          </div>
        </div>
      )}
      {step === "choice" && (
        <div className="flex flex-col gap-3">
          <FirstChoiceCard onDone={() => setStep("profile")} />
          <div className="flex gap-2">
            <Button variant="ghost" onClick={() => setStep("profile")}>
              Salta
            </Button>
          </div>
        </div>
      )}
      {step === "profile" && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            create.mutate()
          }}
        >
          <p className="text-sm">
            Come ti chiami? Il resto lo prendiamo dai tuoi documenti.
          </p>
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
      {step === "wishes" && (
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            wishes.mutate()
          }}
        >
          <p className="text-sm">
            Che lavoro cerchi e dove? Serve alla ricerca degli annunci; puoi
            cambiarlo quando vuoi nelle Preferenze.
          </p>
          <Label htmlFor="wroles">Mansioni (separate da virgola)</Label>
          <Input
            id="wroles"
            placeholder="Es. Magazziniere, Carrellista"
            value={roles}
            onChange={(e) => setRoles(e.target.value)}
          />
          <Label htmlFor="wzone">Zona (comune)</Label>
          <ZonePicker id="wzone" value={zone} onChange={setZone} />
          <div className="flex gap-2">
            <Button type="submit" disabled={wishes.isPending}>
              Continua
            </Button>
            <Button type="button" variant="ghost" onClick={next}>
              Salta
            </Button>
          </div>
        </form>
      )}
      {step === "cv" && profileId && (
        <div className="flex flex-col gap-3">
          <p className="text-sm">
            Carica il tuo CV o altri documenti: SearchJob li legge e compila il
            profilo da solo.
          </p>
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
