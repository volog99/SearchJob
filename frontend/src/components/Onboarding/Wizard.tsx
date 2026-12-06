// Primo avvio (C8, R7b): una pagina a sé in 4 passi, come nel prototipo: logo, «Primo avvio · passo n di 4», barra a
// 4 segmenti e una scheda centrata. Niente barra laterale: non si esce a metà dal giro.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import {
  AppSettingsService,
  ProfileDataService,
  ProfilesService,
  VaultService,
} from "@/client"
import ZonePicker from "@/components/Common/ZonePicker"
import AiStep from "@/components/Onboarding/AiStep"
import CvStep from "@/components/Onboarding/CvStep"
import DataStep, { type DataDraft } from "@/components/Onboarding/DataStep"
import {
  createFirstProfile,
  endOnboarding,
  previousStep,
  progressOf,
  type StepId,
  startOnboarding,
  stepOrder,
} from "@/components/Onboarding/onboardingState"
import { wishesBody } from "@/components/Onboarding/wishes"
import FirstChoiceCard, {
  firstChoiceQuery,
  pendingChoices,
} from "@/components/Settings/FirstChoiceCard"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"
import { setActiveProfile } from "@/hooks/useActiveProfile"
import { K, PROFILES_KEY } from "@/lib/queryKeys"

// Titoli come nel prototipo; «choice» solo se c'è un modello da scegliere (Provider AI liberi §6)
// Ordine del prototipo (C8): il CV si legge sul PC prima di scegliere l'AI, i dati letti si controllano dopo
const TITLES: Record<StepId, string> = {
  vault: "Proteggi i tuoi dati",
  cv: "Il tuo CV",
  ai: "Come usare l'AI",
  choice: "Con quale AI leggere foto e siti",
  data: "I tuoi dati",
  wishes: "Cosa cerchi e dove",
}

function Progress({ step }: { step: StepId }) {
  const { filled, total, label } = progressOf(step)
  return (
    <div
      role="progressbar"
      aria-label="Avanzamento del primo avvio"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={filled}
      aria-valuetext={label}
      className="flex gap-1"
    >
      {Array.from({ length: total }, (_, i) => (
        <span
          // biome-ignore lint/suspicious/noArrayIndexKey: i segmenti sono sempre 4, nello stesso ordine
          key={i}
          data-testid="segmento"
          data-filled={i < filled}
          className={`h-1 flex-1 rounded-full ${i < filled ? "bg-foreground" : "bg-border-strong"}`}
        />
      ))}
    </div>
  )
}

/** `vaultReady`: la cassaforte si è già aperta da sola (spec 2026-11-12), il passo della master password si salta. */
export default function Wizard({
  vaultReady = false,
}: {
  vaultReady?: boolean
}) {
  const [step, setStep] = useState<StepId>(vaultReady ? "cv" : "vault")
  const [withChoice, setWithChoice] = useState(false)
  const order = stepOrder({ vaultReady, withChoice })
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [profileId, setProfileId] = useState<string | null>(null)
  const [roles, setRoles] = useState("")
  const [zone, setZone] = useState<string | null>(null)
  const [draft, setDraft] = useState<DataDraft | null>(null)
  const queryClient = useQueryClient()
  const next = () => setStep((s) => order[order.indexOf(s) + 1] ?? s)
  const before = previousStep(order, step)
  const back = before ? () => setStep(before) : null
  // un avviso (per esempio «Salvato») non resta a schermo da un passo all'altro
  // biome-ignore lint/correctness/useExhaustiveDependencies: si pulisce a ogni cambio di passo
  useEffect(() => {
    toast.dismiss()
  }, [step])
  // dopo «Come usare l'AI»: il passo della scelta compare solo se c'è un modello collegato da scegliere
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
    setStep(ask ? "choice" : "data")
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
  // il CV si carica nel profilo: nasce subito, con un nome provvisorio (se c'è già, con un numero in più)
  const create = useMutation({
    mutationFn: () =>
      createFirstProfile(
        async (name) =>
          (await ProfilesService.createProfile({ body: { name } })).data.id,
      ),
    onSuccess: (id) => {
      if (id) {
        setActiveProfile(id)
        setProfileId(id)
      }
    },
  })
  const creating = useRef(false)
  useEffect(() => {
    if (step !== "cv" || profileId || creating.current) return
    creating.current = true
    create.mutate(undefined, { onSettled: () => (creating.current = false) })
  }, [step, profileId, create])

  const wishes = useMutation({
    mutationFn: () =>
      ProfileDataService.dataPutPreferences({
        path: { profile_id: profileId ?? "" },
        body: wishesBody(roles, zone),
      }),
    onSettled: finish, // anche se il salvataggio non riesce: si completa dopo dalle Preferenze
  })

  const { label } = progressOf(step)
  return (
    <div className="flex min-h-screen justify-center bg-background px-4 py-8">
      <div className="flex w-full max-w-[560px] flex-col gap-6">
        <header className="flex items-baseline gap-3">
          <span className="text-lg font-semibold">SearchJob</span>
          <span className="text-sm text-muted-foreground">
            Primo avvio · {label}
          </span>
        </header>
        <Progress step={step} />
        <main className="flex flex-col gap-4 rounded-xl border bg-card p-6">
          {(step === "vault" || step === "cv") && (
            <p className="text-sm text-muted-foreground">
              Iniziamo con SearchJob
            </p>
          )}
          <h1 className="text-xl font-semibold" data-testid="titolo-passo">
            {TITLES[step]}
          </h1>
          {step === "vault" && (
            <form
              className="flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault()
                setup.mutate()
              }}
            >
              <p className="text-sm text-foreground-secondary">
                Scegli una password solo tua: chiude a chiave i tuoi documenti e
                le password dei servizi. Non si può recuperare: scrivila in un
                posto sicuro.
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
              <div className="flex justify-end">
                <Button
                  type="submit"
                  disabled={
                    password.length < 8 ||
                    password !== confirm ||
                    setup.isPending
                  }
                >
                  Continua
                </Button>
              </div>
            </form>
          )}
          {step === "ai" && (
            <AiStep checking={checking} onNext={afterAi} onBack={back} />
          )}
          {step === "choice" && (
            <div className="flex flex-col gap-3">
              <FirstChoiceCard onDone={() => setStep("data")} />
              <div className="flex gap-2">
                {back && (
                  <Button variant="ghost" onClick={back}>
                    Indietro
                  </Button>
                )}
                <span className="flex-1" />
                <Button variant="ghost" onClick={() => setStep("data")}>
                  Salta
                </Button>
              </div>
            </div>
          )}
          {step === "cv" && (
            <CvStep
              profileId={profileId}
              failed={create.isError || (create.isSuccess && !profileId)}
              onNext={next}
            />
          )}
          {step === "data" && (
            <DataStep
              profileId={profileId}
              onNext={next}
              onBack={back}
              draft={draft}
              onDraft={setDraft}
            />
          )}
          {step === "wishes" && (
            <form
              className="flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault()
                wishes.mutate()
              }}
            >
              <p className="text-sm text-foreground-secondary">
                Serve alla ricerca degli annunci; puoi cambiarlo quando vuoi
                nelle Preferenze.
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
              <div className="flex flex-wrap gap-2">
                {back && (
                  <Button type="button" variant="ghost" onClick={back}>
                    Indietro
                  </Button>
                )}
                <span className="flex-1" />
                <Button type="button" variant="ghost" onClick={finish}>
                  Salta
                </Button>
                <Button type="submit" disabled={wishes.isPending}>
                  Fine
                </Button>
              </div>
            </form>
          )}
        </main>
      </div>
    </div>
  )
}
