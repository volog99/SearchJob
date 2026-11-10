import { useMutation } from "@tanstack/react-query"
import { ExternalLink } from "lucide-react"
import { useRef, useState } from "react"

import { type CatalogItem, CatalogService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useActiveProfile from "@/hooks/useActiveProfile"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "./errorText"
import GmailGuide from "./GmailGuide"

type Field = {
  id: string
  etichetta: string
  tipo?: "testo" | "email" | "url" | "numero" | "segreto"
  facoltativo?: boolean
}
type Spec = {
  tipo?: string
  descrizione?: string
  avvertenze?: string
  aiuto?: string
  comando?: string[]
  url?: string
  termini?: { avviso: string }
  campi?: Field[]
}
const INPUT: Record<string, string> = {
  email: "email",
  url: "url",
  numero: "number",
  segreto: "password",
}

/** Il modello `{campo}` con i valori scritti: il comando completo si vede prima di salvare. */
const filled = (parts: string[], values: Record<string, string>) =>
  parts
    .map((p) => p.replace(/\{(\w+)\}/g, (_, k) => values[k] || `{${k}}`))
    .join(" ")

/** Scheda di una voce della libreria (spec Selezione rapida §5.3): solo i campi richiesti, «Verifica» poi «Salva». */
export default function ConnectorSetupCard({
  item,
  onSaved,
}: {
  item: CatalogItem
  onSaved: () => void
}) {
  const spec = (item.data ?? {}) as Spec
  const fields = spec.campi ?? []
  const { profiles, active } = useActiveProfile()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [values, setValues] = useState<Record<string, string>>({})
  const [profileId, setProfileId] = useState("")
  const [accept, setAccept] = useState(false)
  const isSource = spec.tipo === "fonte"
  const profile = profileId || active?.id || ""
  const missing = fields.some((f) => !f.facoltativo && !values[f.id]?.trim())
  const body = {
    values,
    profile_id: isSource ? profile || null : null,
    accept_terms: accept,
  }
  const check = useMutation({
    mutationFn: () =>
      CatalogService.verifyConnector({
        path: { item_id: item.id },
        body,
      }).then((r) => r.data),
  })
  const saving = useRef(false) // blocco sincrono contro il doppio clic (regola 51)
  const save = useMutation({
    mutationFn: () =>
      CatalogService.saveConnector({ path: { item_id: item.id }, body }).then(
        (r) => r.data,
      ),
    onSuccess: (r) => {
      showSuccessToast(r?.message ?? "Salvato")
      onSaved()
    },
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () => {
      saving.current = false
    },
  })
  const set = (id: string, v: string) => {
    setValues({ ...values, [id]: v })
    check.reset()
  }
  return (
    <div
      className="flex flex-col gap-3 rounded-md border p-3"
      data-testid="scheda-connettore"
    >
      <p className="font-medium">{item.label}</p>
      {spec.descrizione && (
        <p className="text-muted-foreground">{spec.descrizione}</p>
      )}
      {item.id === "gmail" ? (
        <GmailGuide />
      ) : (
        spec.avvertenze && <p className="text-amber-700">{spec.avvertenze}</p>
      )}
      {spec.aiuto && (
        <a
          href={spec.aiuto}
          target="_blank"
          rel="noreferrer noopener"
          className="inline-flex items-center gap-1 self-start text-primary"
        >
          Come ottenerla <ExternalLink className="size-3" aria-hidden />
        </a>
      )}
      {fields.map((f) => (
        <div key={f.id} className="flex flex-col gap-1">
          <Label htmlFor={`campo-${f.id}`}>
            {f.etichetta}
            {f.facoltativo && " (facoltativo)"}
          </Label>
          <Input
            id={`campo-${f.id}`}
            type={INPUT[f.tipo ?? ""] ?? "text"}
            autoComplete={f.tipo === "segreto" ? "new-password" : undefined}
            value={values[f.id] ?? ""}
            onChange={(e) => set(f.id, e.target.value)}
          />
        </div>
      ))}
      {spec.tipo === "mcp_locale" && spec.comando && (
        <p className="break-all font-mono text-xs">
          Comando completo: {filled(spec.comando, values)}
        </p>
      )}
      {isSource && (
        <div className="flex flex-col gap-1">
          <Label htmlFor="connettore-profilo">Profilo</Label>
          <select
            id="connettore-profilo"
            className="h-9 rounded-md border bg-transparent px-2"
            value={profile}
            onChange={(e) => setProfileId(e.target.value)}
          >
            {profiles.length === 0 && <option value="">Nessun profilo</option>}
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      )}
      {spec.termini && (
        <label className="flex items-start gap-2 rounded-md border border-amber-500 p-2">
          <input
            type="checkbox"
            checked={accept}
            onChange={(e) => setAccept(e.target.checked)}
          />
          <span>{spec.termini.avviso}</span>
        </label>
      )}
      {check.data && (
        <p
          role="status"
          className={check.data.ok ? "text-green-700" : "text-destructive"}
        >
          {check.data.message}
        </p>
      )}
      {check.isError && (
        <p role="status" className="text-destructive">
          {errorText(check.error)}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          variant="outline"
          disabled={missing || check.isPending}
          onClick={() => check.mutate()}
        >
          {check.isPending ? "Verifico…" : "Verifica"}
        </Button>
        <Button
          disabled={
            missing ||
            save.isPending ||
            (Boolean(spec.termini) && !accept) ||
            (isSource && !profile)
          }
          onClick={() => {
            if (saving.current) return
            saving.current = true
            save.mutate()
          }}
        >
          {save.isPending ? "Salvo…" : "Salva"}
        </Button>
      </div>
    </div>
  )
}
