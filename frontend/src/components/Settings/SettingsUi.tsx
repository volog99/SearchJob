import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Clock } from "lucide-react"
import { useEffect } from "react"

import { AppSettingsService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import PageHeader from "@/components/Common/PageHeader"
import SaveIndicator from "@/components/Common/SaveIndicator"
import { Button } from "@/components/ui/button"
import { useSaveStatus } from "@/hooks/useSaveStatus"
import { formatDateTime } from "@/lib/dates"
import { type SectionId, sectionOf } from "./settingsFields"
import {
  CHANGES_KEY,
  fetchChanges,
  fetchLevels,
  formatValue,
  LEVELS_KEY,
  labelOfKey,
  undoChange,
} from "./settingsLog"
import { SAVES_ALONE } from "./settingsSectionList"
import {
  APP_SETTINGS_KEY,
  errorReason,
  setSaveState,
  useSaveState,
} from "./useAppSettings"

/** «Salvataggio…» → «Salvato alle HH:MM» solo dopo la risposta del server; errore con «Riprova».
 *  Lo stesso indicatore delle altre pagine (SaveIndicator), e la barra di stato in basso lo legge. */
export function SaveStatus() {
  const state = useSaveState()
  const { savedAt, mark } = useSaveStatus()
  useEffect(() => mark(state.kind), [state.kind, mark])
  return (
    <SaveIndicator
      status={state.kind}
      savedAt={savedAt}
      reason={state.kind === "error" ? state.reason : undefined}
      onRetry={state.kind === "error" ? state.retry : undefined}
    />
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
      {/* Il titolo della sezione è l'h1 della pagina (R9b: «Impostazioni» sta nelle briciole di pane),
          così «Vai al contenuto» e l'annuncio del cambio pagina dicono la sezione. */}
      <PageHeader
        className="mb-0"
        title={section?.title}
        subtitle={`${section?.description ?? ""} ${SAVES_ALONE}`.trim()}
      />
      {section?.adminOnly && !admin && (
        <p className="text-sm text-warning">Le modifica l'amministratore.</p>
      )}
      {id !== "registro" && <LastChange id={id} admin={admin} />}
    </div>
  )
}

/** «Ultima modifica: voce prima → dopo · quando · chi», con Annulla se si può. */
function LastChange({ id, admin }: { id: SectionId; admin: boolean }) {
  const queryClient = useQueryClient()
  const log = useQuery({
    queryKey: [...CHANGES_KEY, id],
    queryFn: () => fetchChanges(id),
    meta: { errorToast: false },
  })
  const levels = useQuery({
    queryKey: LEVELS_KEY,
    queryFn: fetchLevels,
    meta: { errorToast: false },
  })
  const last = log.data?.[0]
  if (!last) return null
  return (
    <div
      data-testid="ultima-modifica"
      className="bg-card mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border px-4 py-3 text-sm text-foreground-secondary"
    >
      <Clock className="size-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        Ultima modifica:{" "}
        <b className="text-foreground">
          {labelOfKey(last.key, last.sub, levels.data)}
        </b>{" "}
        {formatValue(last.key, last.sub, last.before)} →{" "}
        {formatValue(last.key, last.sub, last.after)} ·{" "}
        {formatDateTime(last.at)} · {last.who || "SearchJob"}
      </span>
      {last.status === "annullabile" && admin && (
        <Button
          size="sm"
          variant="ghost"
          onClick={() => undoChange(last.id, queryClient)}
        >
          Annulla
        </Button>
      )}
      <Button size="sm" variant="ghost" asChild>
        <Link to="/settings/$section" params={{ section: "registro" }}>
          Registro
        </Link>
      </Button>
    </div>
  )
}

/** «Ripristina predefiniti» in fondo alla sezione: solo i campi della sezione, con conferma. */
export function ResetDefaults({ section }: { section: SectionId }) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const reset = useMutation({
    mutationFn: () =>
      AppSettingsService.resetAppSettings({
        body: { section: section === "sistema" ? "ai" : section } as never,
      }).then((r) => r.data),
    onMutate: () => setSaveState({ kind: "saving" }),
    onSuccess: (data) => {
      queryClient.setQueryData(APP_SETTINGS_KEY, data)
      queryClient.invalidateQueries() // anche i riquadri ospitati (regole di lettura, livello AI)
      setSaveState({ kind: "saved" })
    },
    onError: (err) =>
      setSaveState({
        kind: "error",
        reason: errorReason(err),
        retry: () => reset.mutate(),
      }),
  })
  return (
    <div className="border-t pt-4">
      <Button
        variant="outline"
        disabled={reset.isPending}
        onClick={async () => {
          // dialogo vero con fuoco, Esc e trappola (A1)
          const ok = await confirm({
            title: "Ripristinare i valori consigliati?",
            description:
              "Riporto ai valori consigliati i campi di questa sezione. Chiavi, account e connettori restano come sono.",
            confirmLabel: "Sì, ripristina",
          })
          if (ok) reset.mutate()
        }}
      >
        Ripristina predefiniti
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
