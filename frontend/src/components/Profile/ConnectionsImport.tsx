// Connessioni di LinkedIn (Connections.csv) nell'anteprima dell'importazione (spec funzioni §2.1, scelta 2b):
// riepilogo, prime righe e scelta di quali portare nella rubrica, segnate «Rete LinkedIn» e nascoste di serie.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import {
  type ConnectionsPreview,
  type LinkedInConnection,
  type NetworkImportSummary,
  ProfilesService,
} from "@/client"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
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

/** Colonne che l'export non ha più (dopo un cambio di LinkedIn si tengono nome e profilo). */
export function missingText(missing: string[] = []): string | null {
  const names = missing.map((m) => MISSING[m] ?? m)
  return names.length
    ? `Il file non ha: ${names.join(", ")}. Si tengono nome e profilo.`
    : null
}

export function personText(r: LinkedInConnection): string {
  const name = [r.first_name, r.last_name].filter(Boolean).join(" ")
  return [name || "Senza nome", r.position, r.company]
    .filter(Boolean)
    .join(" · ")
}

/** Esito dalla risposta del server, con i numeri veri (nuovi, uniti, scartati). */
export function summaryText(s: NetworkImportSummary): string {
  return `Rete LinkedIn: ${s.created ?? 0} nuovi, ${s.merged ?? 0} già in rubrica, ${s.skipped ?? 0} scartati`
}

export default function ConnectionsImport({
  profileId,
  file,
  connections,
}: {
  profileId: string
  file: File
  connections: ConnectionsPreview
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
        <p className="text-sm" role="status">
          {summaryText(done)}
        </p>
      ) : (
        <div className="flex flex-wrap items-end gap-3">
          <fieldset className="flex flex-col gap-1">
            <legend className="text-sm">Quali aggiungere</legend>
            {SCOPES.map((s) => (
              <div key={s.value} className="flex items-center gap-2">
                <input
                  type="radio"
                  id={`ambito-${s.value}`}
                  name="ambito-connessioni"
                  checked={scope === s.value}
                  onChange={() => setScope(s.value)}
                />
                <Label htmlFor={`ambito-${s.value}`}>{s.label}</Label>
              </div>
            ))}
          </fieldset>
          <Button
            variant="outline"
            className="ml-auto"
            disabled={connections.importable === 0 || save.isPending}
            onClick={() => {
              if (sending.current) return
              sending.current = true
              save.mutate()
            }}
          >
            Aggiungi alla rubrica
          </Button>
        </div>
      )}
    </section>
  )
}
