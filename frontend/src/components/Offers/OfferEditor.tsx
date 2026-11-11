// Correzione a mano dei dati di un'offerta (spec Confronto offerte §2): l'origine diventa «a mano».
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { OffersService } from "@/client"
import PresetInput from "@/components/Common/PresetInput"
import { typedNumber } from "@/components/Settings/numberInput"
import { errorReason } from "@/components/Settings/useAppSettings"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { K } from "@/lib/queryKeys"
import { CONTRACTS, SCHEDULES } from "@/lib/workOptions"
import {
  type Benefit,
  benefitsText,
  parseBenefits,
  presetValue,
  sameText,
} from "./offerForm"

type Details = Record<string, unknown>

export default function OfferEditor({
  appId,
  details,
  onClose,
}: {
  appId: string
  details: Details
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const savedBenefits = Array.isArray(details.benefit)
    ? (details.benefit as Benefit[])
    : []
  const [form, setForm] = useState<Record<string, string>>({
    ral: details.ral != null ? String(details.ral) : "",
    prova_giorni:
      details.prova_giorni != null ? String(details.prova_giorni) : "",
    // «tempo indeterminato» dall'annuncio = la scelta «Tempo indeterminato», non «Altro…»
    contratto: presetValue((details.contratto as string) ?? "", CONTRACTS),
    orario: presetValue((details.orario as string) ?? "", SCHEDULES),
    scadenza_risposta: (details.scadenza_risposta as string) ?? "",
    benefit: benefitsText(savedBenefits),
  })
  const save = useMutation({
    mutationFn: () => {
      const next: Record<string, unknown> = {
        ral: typedNumber(form.ral, null),
        prova_giorni: typedNumber(form.prova_giorni, null),
        contratto: form.contratto || null,
        orario: form.orario || null,
        scadenza_risposta: form.scadenza_risposta || null,
      }
      // solo i campi cambiati: così gli altri restano «dall'annuncio»
      const body = Object.fromEntries(
        Object.entries(next).filter(
          ([k, v]) => !sameText(v, details[k] ?? null),
        ),
      )
      // l'elenco si sostituisce intero, e solo se è cambiato; vuoto = tolti tutti
      if (form.benefit.trim() !== benefitsText(savedBenefits).trim())
        body.benefit = parseBenefits(form.benefit)
      return OffersService.updateOffer({
        path: { application_id: appId },
        body,
      })
    },
    onMutate: () => setError(null),
    onSuccess: onClose,
    onError: (err) => setError(errorReason(err)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.offers] }),
  })
  const field = (key: string, label: string, type = "text") => (
    <div className="flex flex-col gap-1">
      <Label htmlFor={`offerta-${appId}-${key}`}>{label}</Label>
      <Input
        id={`offerta-${appId}-${key}`}
        type={type}
        inputMode={
          type === "text" && key !== "contratto" && key !== "orario"
            ? "decimal"
            : undefined
        }
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </div>
  )
  // contratto e orario: le scelte delle Preferenze, più «Altro…» per scrivere a mano
  const choice = (key: string, label: string, options: string[]) => (
    <div className="flex flex-col gap-1">
      <Label htmlFor={`offerta-${appId}-${key}`}>{label}</Label>
      <PresetInput
        id={`offerta-${appId}-${key}`}
        value={form[key] ?? ""}
        onChange={(v) => setForm({ ...form, [key]: v })}
        presets={[
          { value: "", label: "—" },
          ...options.map((o) => ({ value: o, label: o })),
        ]}
      />
    </div>
  )
  return (
    <div className="flex flex-col gap-2 rounded-md border p-2">
      {field("ral", "RAL proposta (€)")}
      {choice("contratto", "Contratto", CONTRACTS)}
      {field("prova_giorni", "Prova (giorni)")}
      {choice("orario", "Orario", SCHEDULES)}
      <div className="flex flex-col gap-1">
        <Label htmlFor={`offerta-${appId}-benefit`}>Welfare e benefit</Label>
        <textarea
          id={`offerta-${appId}-benefit`}
          className="min-h-16 rounded-md border px-2 py-1 text-sm"
          placeholder={"Uno per riga, es.\nBuoni pasto: 8\nWelfare: 50"}
          value={form.benefit}
          onChange={(e) => setForm({ ...form, benefit: e.target.value })}
        />
        <p className="text-xs text-muted-foreground">
          Uno per riga; il numero dopo i due punti è il valore in € al mese.
        </p>
      </div>
      {field("scadenza_risposta", "Rispondere entro", "date")}
      {error && <p className="text-xs text-destructive">{error}</p>}
      <div className="flex gap-2">
        <Button
          size="sm"
          onClick={() => save.mutate()}
          disabled={save.isPending}
        >
          Salva
        </Button>
        <Button size="sm" variant="ghost" onClick={onClose}>
          Annulla
        </Button>
      </div>
    </div>
  )
}
