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
import { CONTRACTS, SCHEDULES } from "@/lib/workOptions"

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
  const [form, setForm] = useState<Record<string, string>>({
    ral: details.ral != null ? String(details.ral) : "",
    prova_giorni:
      details.prova_giorni != null ? String(details.prova_giorni) : "",
    contratto: (details.contratto as string) ?? "",
    orario: (details.orario as string) ?? "",
    scadenza_risposta: (details.scadenza_risposta as string) ?? "",
    welfare: String(
      (
        (details.benefit as { nome?: string; valore_mese?: number }[]) ?? []
      ).find((b) => b.nome === "Welfare")?.valore_mese ?? "",
    ),
  })
  const save = useMutation({
    mutationFn: () => {
      const benefit =
        (details.benefit as { nome: string; valore_mese?: number }[]) ?? []
      const welfare = typedNumber(form.welfare, null)
      const next: Record<string, unknown> = {
        ral: typedNumber(form.ral, null),
        prova_giorni: typedNumber(form.prova_giorni, null),
        contratto: form.contratto || null,
        orario: form.orario || null,
        scadenza_risposta: form.scadenza_risposta || null,
      }
      // solo i campi cambiati: così gli altri restano «dall'annuncio»
      const body = Object.fromEntries(
        Object.entries(next).filter(([k, v]) => v !== (details[k] ?? null)),
      )
      const oldWelfare =
        benefit.find((b) => b.nome === "Welfare")?.valore_mese ?? null
      if ((welfare ?? null) !== oldWelfare)
        // la voce «Welfare» si sostituisce, non si somma; vuota = tolta
        body.benefit = [
          ...benefit.filter((b) => b.nome !== "Welfare"),
          ...(welfare ? [{ nome: "Welfare", valore_mese: welfare }] : []),
        ]
      return OffersService.updateOffer({
        path: { application_id: appId },
        body,
      })
    },
    onMutate: () => setError(null),
    onSuccess: onClose,
    onError: (err) => setError(errorReason(err)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["offers"] }),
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
      {field("welfare", "Welfare (€/mese)")}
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
