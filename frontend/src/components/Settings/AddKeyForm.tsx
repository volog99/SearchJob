import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { type CatalogItem, type KeyCheck, KeysService } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { K } from "@/lib/queryKeys"
import KeyRisk from "./KeyRisk"
import { KEYS_QUERY } from "./KeyRow"
import { cleanKey, guessServices } from "./keyGuess"
import { type Offer, OfferList, RoleRecommendation } from "./ModelOffers"
import SubscriptionNotice from "./SubscriptionNotice"
import { errorReason } from "./useAppSettings"

type Field = { id: string; nome?: string; segreto?: boolean }

const AI_FIELDS: Field[] = [{ id: "api_key", nome: "Chiave", segreto: true }]

/** Campi da chiedere per il servizio scelto: quelli di `keys.yaml`, o la chiave del provider AI. */
function fieldsOf(item: CatalogItem | null): Field[] {
  if (!item) return []
  const data = (item.data ?? {}) as Record<string, unknown>
  if (data.tipo === "servizio") return (data.campi as Field[]) ?? []
  if (data.tipo === "locale" || data.tipo === "abbonamento") return [] // abbonamento: login nel terminale
  return AI_FIELDS
}

/** Aggiungi una chiave: scegli il servizio, incolla, verifica, salva (§6.2). */
export default function AddKeyForm({
  initialService,
  only,
  onDone,
}: {
  initialService?: string
  only?: "ai" | "servizio"
  onDone?: () => void
}) {
  const queryClient = useQueryClient()
  const catalog = useQuery(catalogQuery("servizi_chiave", "", "", 200)).data
  const [picked, setPicked] = useState<CatalogItem | null>(null)
  const item =
    picked ?? catalog?.items.find((i) => i.id === initialService) ?? null
  const [values, setValues] = useState<Record<string, string>>({})
  const [baseUrl, setBaseUrl] = useState("")
  const [label, setLabel] = useState("")
  const [check, setCheck] = useState<KeyCheck | null>(null)
  const [error, setError] = useState<string | null>(null)
  const data = (item?.data ?? {}) as Record<string, unknown>
  const local = data.tipo === "locale"
  const subscription = data.tipo === "abbonamento"
  const unavailable = subscription && data.disponibile === false
  const fields = fieldsOf(item)
  const prefix = data.prefisso_chiave as string | undefined
  const body = () => ({
    service: item?.id ?? "",
    values: Object.fromEntries(
      Object.entries(values).map(([k, v]) => [k, cleanKey(v)]),
    ),
    base_url: local ? baseUrl.trim() || null : null,
  })
  const reset = () => {
    setValues({})
    setBaseUrl("")
    setLabel("")
    setCheck(null)
    setError(null)
  }
  const verify = useMutation({
    mutationFn: () =>
      KeysService.verifyNewKey({ body: body() }).then((r) => r.data),
    onMutate: () => setError(null),
    onSuccess: (data) => setCheck(data),
    onError: (err) => setError(errorReason(err)),
  })
  const saving = useRef(false) // regola 51: un clic doppio non crea due chiavi
  const save = useMutation({
    mutationFn: () =>
      KeysService.createKey({
        body: { ...body(), label: label.trim() || null },
      }),
    onSuccess: () => {
      reset()
      setPicked(null)
      onDone?.()
    },
    onError: (err) => setError(errorReason(err)),
    onSettled: () => {
      saving.current = false
      queryClient.invalidateQueries({ queryKey: KEYS_QUERY })
      queryClient.invalidateQueries({ queryKey: [K.ai] })
    },
  })
  const kindOk = (i: CatalogItem) =>
    !only ||
    (only === "servizio") ===
      ((i.data as { tipo?: string })?.tipo === "servizio")
  const filled = fields.every((f) => (values[f.id] ?? "").trim())
  const guessed = guessServices(values.api_key ?? "")
  const elsewhere =
    item && guessed.length && !guessed.includes(item.id)
      ? guessed
          .map((id) => catalog?.items.find((i) => i.id === id))
          .filter((i): i is CatalogItem => !!i && kindOk(i))
      : []
  const prefixWarn =
    !elsewhere.length &&
    prefix &&
    values.api_key?.trim() &&
    !values.api_key.trim().startsWith(prefix)
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-dashed p-3">
      <div className="flex flex-col gap-1">
        <Label htmlFor="nuova-chiave-servizio">Servizio</Label>
        <CatalogPicker
          id="nuova-chiave-servizio"
          type="servizi_chiave"
          allowCustom={false}
          placeholder="Cerca un servizio…"
          value={item ? [{ id: item.id, label: item.label }] : []}
          onChange={(_, chosen) => {
            if (chosen && !kindOk(chosen)) return
            setPicked(chosen ?? null)
            reset()
          }}
        />
        {item?.description && (
          <span className="text-xs text-muted-foreground">
            {item.description}
            {typeof data.console === "string" && (
              <>
                {" "}
                <a
                  href={data.console}
                  target="_blank"
                  rel="noreferrer"
                  className="underline"
                >
                  {subscription
                    ? "Come installare Claude Code"
                    : "Dove si prende la chiave"}
                </a>
              </>
            )}
          </span>
        )}
      </div>
      {item && <KeyRisk service={item.id} />}
      {subscription && (
        <SubscriptionNotice
          terms={data.termini as string | undefined}
          unavailable={unavailable}
        />
      )}
      {item && !unavailable && (
        <>
          {fields.map((f) => (
            <div key={f.id} className="flex flex-col gap-1">
              <Label htmlFor={`nuova-chiave-${f.id}`}>{f.nome ?? f.id}</Label>
              <Input
                id={`nuova-chiave-${f.id}`}
                type={f.segreto ? "password" : "text"}
                autoComplete="off"
                placeholder={f.id === "api_key" && prefix ? `${prefix}…` : ""}
                value={values[f.id] ?? ""}
                onChange={(e) => {
                  setValues({ ...values, [f.id]: e.target.value })
                  setCheck(null)
                }}
              />
            </div>
          ))}
          {elsewhere.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-warning">
              <span>
                Sembra una chiave {elsewhere.map((i) => i.label).join(" o ")}:
                vuoi usarla lì?
              </span>
              {elsewhere.map((i) => (
                <Button
                  key={i.id}
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setPicked(i)
                    setCheck(null)
                  }}
                >
                  Usala per {i.label}
                </Button>
              ))}
            </div>
          )}
          {prefixWarn && (
            <span className="text-xs text-warning">
              Di solito queste chiavi iniziano con «{prefix}»: controlla di aver
              copiato quella giusta.
            </span>
          )}
          {local && (
            <div className="flex flex-col gap-1">
              <Label htmlFor="nuova-chiave-indirizzo">Indirizzo</Label>
              <Input
                id="nuova-chiave-indirizzo"
                placeholder={(data.url as string) ?? ""}
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
              />
              <span className="text-xs text-muted-foreground">
                Facoltativo: vuoto = indirizzo predefinito.
              </span>
            </div>
          )}
          <div className="flex flex-col gap-1">
            <Label htmlFor="nuova-chiave-nome">Nome (facoltativo)</Label>
            <Input
              id="nuova-chiave-nome"
              className="w-60"
              placeholder="es. Personale"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
          </div>
          {check && (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              {check.ok ? (
                <Badge variant="secondary">Chiave valida</Badge>
              ) : (
                <span className="text-destructive">
                  {check.reason ?? "Chiave non valida"}
                </span>
              )}
              {check.ok && (check.offers?.length ?? 0) > 0 && (
                <span className="text-muted-foreground">
                  {check.offers?.length}{" "}
                  {data.tipo === "servizio" ? "servizi" : "modelli"} disponibili
                </span>
              )}
            </div>
          )}
          {check?.ok && data.tipo !== "servizio" && (
            <>
              <OfferList offers={(check.offers ?? []) as Offer[]} models />
              <RoleRecommendation rows={check.would_use ?? []} />
            </>
          )}
          {error && <span className="text-sm text-destructive">{error}</span>}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={!filled || verify.isPending}
              onClick={() => verify.mutate()}
            >
              {verify.isPending ? "Verifica…" : "Verifica"}
            </Button>
            <Button
              disabled={!filled || save.isPending}
              onClick={() => {
                if (saving.current) return
                saving.current = true
                save.mutate()
              }}
            >
              {check && !check.ok ? "Salva comunque" : "Salva"}
            </Button>
          </div>
        </>
      )}
    </div>
  )
}
