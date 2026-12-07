// Connessioni di LinkedIn (Connections.csv) nell'anteprima dell'importazione (spec funzioni §2.1, scelta 2b):
// riepilogo, prime righe e scelta di quali portare nella rubrica, segnate «Rete LinkedIn» e nascoste di serie.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useRef, useState } from "react"

import {
  type ConnectionsPreview,
  type LinkedInConnection,
  type NetworkImportSummary,
  ProfilesService,
} from "@/client"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { K, refetchAfterWrite } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export type Scope = "all" | "known_companies"

export const SCOPES: { value: Scope; label: string }[] = [
  { value: "all", label: "Tutte" },
  {
    value: "known_companies",
    label: "Solo chi lavora in aziende dei tuoi annunci",
  },
]

const MISSING: Record<string, string> = {
  Company: "azienda",
  Position: "ruolo",
  "Email Address": "email",
}

/** Riepilogo dell'anteprima: quante, quante si possono aggiungere, quante con l'email. */
export function connectionsText(c: ConnectionsPreview): string {
  const parts = [
    `${c.total} ${c.total === 1 ? "connessione" : "connessioni"}`,
    `${c.importable} da aggiungere`,
    `${c.with_email} con l'email`,
  ]
  return parts.join(" · ")
}

/** Colonne che l'export non ha più, o ha vuote (dopo un cambio di LinkedIn si tengono nome e profilo). */
export function missingText(missing: string[] = []): string | null {
  const names = missing.map((m) => MISSING[m] ?? m)
  if (!names.length) return null
  const kept = missing.some((m) => m === "Company" || m === "Position")
    ? " Si tengono nome e profilo."
    : ""
  return `Il file non ha: ${names.join(", ")}.${kept}`
}

/** Le scelte con quante connessioni porta ciascuna. */
export function scopeLabels(c: ConnectionsPreview): string[] {
  const count = {
    all: c.importable,
    known_companies: c.in_known_companies ?? 0,
  }
  return SCOPES.map((s) => `${s.label} (${count[s.value]})`)
}

/** Chiudendo l'importazione senza aver aggiunto le connessioni che c'erano, lo si dice. */
export function leftBehind(
  c: ConnectionsPreview | null | undefined,
  added: boolean,
): string | null {
  return c && c.importable > 0 && !added
    ? "Connessioni di LinkedIn non aggiunte alla rubrica: puoi farlo quando vuoi da «Importa da LinkedIn o Europass»."
    : null
}

export function personText(r: LinkedInConnection): string {
  const name = [r.first_name, r.last_name].filter(Boolean).join(" ")
  return [name || "Senza nome", r.position, r.company]
    .filter(Boolean)
    .join(" · ")
}

/** Esito dalla risposta del server, con i numeri veri (nuovi, uniti, scartati, fuori dalla scelta). */
export function summaryText(s: NetworkImportSummary): string {
  const out = s.out_of_scope ? `, ${s.out_of_scope} fuori dalla scelta` : ""
  return `Rete LinkedIn: ${s.created ?? 0} nuovi, ${s.merged ?? 0} già in rubrica, ${s.skipped ?? 0} scartati${out}`
}

export default function ConnectionsImport({
  profileId,
  file,
  connections,
  onAdded,
  onClose,
}: {
  profileId: string
  file: File
  connections: ConnectionsPreview
  onAdded?: () => void // aggiunte: chiudendo la finestra non si avvisa più
  onClose?: () => void // «Vedi la rete in Contatti» chiude la finestra
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [scope, setScope] = useState<Scope>("all")
  const [done, setDone] = useState<NetworkImportSummary>()
  const sending = useRef(false) // doppio clic: una sola richiesta (errore 51)
  const save = useMutation({
    mutationFn: () =>
      ProfilesService.applyConnections({
        path: { profile_id: profileId },
        body: { file, scope },
      }),
    onSuccess: async ({ data }) => {
      setDone(data.summary)
      onAdded?.()
      showSuccessToast(summaryText(data.summary))
      await refetchAfterWrite(queryClient, [K.contacts])
      await refetchAfterWrite(queryClient, [K.knownContacts])
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      sending.current = false
    },
  })
  const missing = missingText(connections.missing ?? [])
  const labels = scopeLabels(connections)
  const sample = connections.sample ?? []
  return (
    <section
      className="flex flex-col gap-2 border-t pt-3"
      aria-labelledby="connessioni-linkedin"
      data-testid="connessioni-linkedin"
    >
      <h3 id="connessioni-linkedin" className="font-semibold">
        Connessioni di LinkedIn
      </h3>
      <p className="text-sm">{connectionsText(connections)}</p>
      <p className="text-muted-foreground text-sm">
        Restano solo su questo computer, segnate «Rete LinkedIn» e nascoste
        dalla rubrica: compaiono in «Chi conosco in questa azienda». Nome e
        cognome non vanno mai all'AI.
      </p>
      {missing && <p className="text-warning text-sm">{missing}</p>}
      {sample.length > 0 && (
        <ul className="text-muted-foreground max-h-40 overflow-y-auto text-sm">
          {sample.map((r, i) => (
            <li key={`${r.url ?? ""}-${i}`} className="break-words">
              {personText(r)}
            </li>
          ))}
        </ul>
      )}
      {done ? (
        <p className="flex flex-wrap gap-x-2 text-sm" role="status">
          <span>{summaryText(done)}</span>
          <Link
            to="/contatti"
            search={{ rete: true }}
            className="underline"
            onClick={onClose}
          >
            Vedi la rete in Contatti
          </Link>
        </p>
      ) : (
        <div className="flex flex-wrap items-end gap-3">
          <fieldset className="flex flex-col gap-1">
            <legend className="text-sm">Quali aggiungere</legend>
            {SCOPES.map((s, i) => (
              <div key={s.value} className="flex items-center gap-2">
                <input
                  type="radio"
                  id={`ambito-${s.value}`}
                  name="ambito-connessioni"
                  checked={scope === s.value}
                  onChange={() => setScope(s.value)}
                />
                <Label htmlFor={`ambito-${s.value}`}>{labels[i]}</Label>
              </div>
            ))}
          </fieldset>
          <LoadingButton
            variant="outline"
            className="ml-auto"
            loading={save.isPending}
            pendingLabel="Aggiungo…"
            disabled={connections.importable === 0}
            onClick={() => {
              if (sending.current) return
              sending.current = true
              save.mutate()
            }}
          >
            Aggiungi alla rubrica
          </LoadingButton>
        </div>
      )}
    </section>
  )
}
