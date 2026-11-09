import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { AppSettingsService } from "@/client"
import { Button } from "@/components/ui/button"
import { type SectionId, sectionOf } from "./settingsFields"
import {
  APP_SETTINGS_KEY,
  errorReason,
  setSaveState,
  useSaveState,
} from "./useAppSettings"

/** «Salvataggio…» → «Salvato» solo dopo la risposta del server; errore con «Riprova». */
export function SaveStatus() {
  const state = useSaveState()
  if (state.kind === "idle") return null
  return (
    <output
      aria-live="polite"
      data-testid="stato-salvataggio"
      className="flex items-center gap-2 text-sm text-muted-foreground"
    >
      {state.kind === "saving" && "Salvataggio…"}
      {state.kind === "saved" && "Salvato"}
      {state.kind === "error" && (
        <>
          <span className="text-destructive">Non salvato: {state.reason}</span>
          <Button size="sm" variant="outline" onClick={state.retry}>
            Riprova
          </Button>
        </>
      )}
    </output>
  )
}

export function SectionHeader({
  id,
  admin,
}: {
  id: SectionId
  admin: boolean
}) {
  const section = sectionOf(id)
  return (
    <div className="flex flex-col gap-1">
      <h2 className="text-xl font-semibold">{section?.title}</h2>
      <p className="text-sm text-muted-foreground">{section?.description}</p>
      {section?.adminOnly && !admin && (
        <p className="text-sm text-amber-700">Le modifica l'amministratore.</p>
      )}
    </div>
  )
}

/** «Ripristina predefiniti» in fondo alla sezione: solo i campi della sezione, con conferma. */
export function ResetDefaults({ section }: { section: SectionId }) {
  const queryClient = useQueryClient()
  const [asking, setAsking] = useState(false)
  const reset = useMutation({
    mutationFn: () =>
      AppSettingsService.resetAppSettings({
        body: { section: section === "chiavi" ? "ai" : section } as never,
      }).then((r) => r.data),
    onMutate: () => setSaveState({ kind: "saving" }),
    onSuccess: (data) => {
      queryClient.setQueryData(APP_SETTINGS_KEY, data)
      queryClient.invalidateQueries() // anche i riquadri ospitati (regole di lettura, livello AI)
      setSaveState({ kind: "saved" })
      setAsking(false)
    },
    onError: (err) =>
      setSaveState({
        kind: "error",
        reason: errorReason(err),
        retry: () => reset.mutate(),
      }),
  })
  if (!asking)
    return (
      <div className="border-t pt-4">
        <Button variant="outline" onClick={() => setAsking(true)}>
          Ripristina predefiniti
        </Button>
      </div>
    )
  return (
    <div className="flex flex-wrap items-center gap-2 border-t pt-4 text-sm">
      <span>
        Riporto ai valori consigliati i campi di questa sezione? Chiavi, account
        e connettori restano come sono.
      </span>
      <Button
        variant="destructive"
        size="sm"
        disabled={reset.isPending}
        onClick={() => reset.mutate()}
      >
        Sì, ripristina
      </Button>
      <Button variant="ghost" size="sm" onClick={() => setAsking(false)}>
        Annulla
      </Button>
    </div>
  )
}

/** Apre il riquadro chiuso che contiene il campo, lo porta in vista e lo evidenzia per 2 secondi. */
export function focusField(anchor: string) {
  const el = document.getElementById(anchor)
  if (!el) return false
  let parent = el.parentElement
  while (parent) {
    if (parent instanceof HTMLDetailsElement) parent.open = true
    parent = parent.parentElement
  }
  const target =
    (el.closest("[data-field],[data-group]") as HTMLElement | null) ?? el
  target.scrollIntoView({ block: "center" })
  target.classList.add("ring-2", "ring-primary", "rounded-md")
  window.setTimeout(
    () => target.classList.remove("ring-2", "ring-primary", "rounded-md"),
    2000,
  )
  return true
}
