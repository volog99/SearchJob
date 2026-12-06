// Primo avvio, passo «I dati letti» (C8, C19): ciò che si è letto dal CV, da controllare e correggere. Vuoto = si
// scrive a mano; nessun campo è obbligatorio.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { CvService, ProfilesService } from "@/client"
import { useQuickRead } from "@/components/Onboarding/CvStep"
import {
  basicsBody,
  type ReadForm,
  readFormStart,
} from "@/components/Onboarding/onboardingState"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errorText } from "@/lib/errorText"
import { PROFILES_KEY } from "@/lib/queryKeys"

const FIELDS: { key: keyof ReadForm; label: string; hint?: string }[] = [
  { key: "name", label: "Nome e cognome", hint: "Es. Marco Bianchi" },
  { key: "email", label: "Email" },
  { key: "phone", label: "Telefono" },
]

export default function DataStep({
  profileId,
  onNext,
}: {
  profileId: string | null
  onNext: () => void
}) {
  const queryClient = useQueryClient()
  const read = useQuickRead(profileId)
  const start = readFormStart(read.data)
  const [form, setForm] = useState<ReadForm>({ name: "", email: "", phone: "" })
  const [addPatente, setAddPatente] = useState(true)
  const touched = useRef(false)
  // i dati letti compaiono nel modulo una volta sola, finché l'utente non scrive
  useEffect(() => {
    if (!touched.current && read.data)
      setForm({ name: start.name, email: start.email, phone: start.phone })
  }, [read.data, start.name, start.email, start.phone])
  const patenti = read.data?.patenti ?? []
  const save = useMutation({
    mutationFn: async () => {
      if (!profileId) return
      const body = basicsBody(form)
      if (body.name)
        await ProfilesService.updateProfile({
          path: { profile_id: profileId },
          body: { name: body.name },
        })
      if (Object.keys(body).length)
        await CvService.editSection({
          path: { profile_id: profileId, section: "basics" },
          body,
        })
      if (addPatente && patenti.length)
        await ProfilesService.addItem({
          path: { profile_id: profileId, section: "patenti" },
          body: { value: { categorie: patenti } },
        })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      onNext()
    },
  })
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        save.mutate()
      }}
    >
      <p className="text-sm">
        {start.read.length
          ? "Ho letto questi dati dal tuo CV: se sono giusti vai avanti, altrimenti correggili."
          : "Scrivi i tuoi dati: li puoi cambiare quando vuoi dal Profilo."}
      </p>
      {FIELDS.map(({ key, label, hint }) => (
        <div key={key} className="flex flex-col gap-1">
          <Label htmlFor={`dato-${key}`}>
            {label}
            {start.read.includes(key) && (
              <span className="ml-2 text-xs font-normal text-muted-foreground">
                letto dal CV
              </span>
            )}
          </Label>
          <Input
            id={`dato-${key}`}
            placeholder={hint}
            value={form[key]}
            onChange={(e) => {
              touched.current = true
              setForm({ ...form, [key]: e.target.value })
            }}
          />
        </div>
      ))}
      {patenti.length > 0 && (
        <Label className="flex items-center gap-2 font-normal">
          <input
            type="checkbox"
            checked={addPatente}
            onChange={(e) => setAddPatente(e.target.checked)}
          />
          Aggiungi la patente {patenti.join(", ")} letta dal CV
        </Label>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorText(save.error, "Non sono riuscito a salvare")}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" disabled={save.isPending}>
          Giusto, continua
        </Button>
        <Button type="button" variant="ghost" onClick={onNext}>
          Lo faccio dopo
        </Button>
      </div>
    </form>
  )
}
