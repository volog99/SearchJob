import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { ApplicationsService, type CatalogItem } from "@/client"
import Box from "@/components/Box/Box"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import DisabledHint from "@/components/Common/DisabledHint"
import { mailAccountHint } from "@/components/Common/disabledReasons"
import Steps from "@/components/Common/Steps"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import GmailGuide, { isGmail } from "./GmailGuide"

type Security = "starttls" | "ssl"
type Server = { host?: string; porta?: number; sicurezza?: Security }

// I server noti vengono dal catalogo (`catalog/connectors.yaml`, tipo `preset_email`).
const smtpOf = (item?: CatalogItem | null) => (item?.data?.smtp ?? {}) as Server
const imapOf = (item?: CatalogItem | null) => (item?.data?.imap ?? {}) as Server
const domainsOf = (item: CatalogItem) => (item.data?.domini ?? []) as string[]

export default function MailSection() {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [address, setAddress] = useState("")
  const [host, setHost] = useState("")
  const [port, setPort] = useState("587")
  const [password, setPassword] = useState("")
  const [imapHost, setImapHost] = useState("")
  const [folder, setFolder] = useState("Annunci")
  const [security, setSecurity] = useState<Security>("starttls")
  const [preset, setPreset] = useState<CatalogItem | null>(null)
  const presets = useQuery(catalogQuery("preset_email", "", "", 200)).data
  const applyPreset = (item: CatalogItem | null) => {
    setPreset(item)
    const smtp = smtpOf(item)
    setHost(smtp.host ?? "")
    setPort(String(smtp.porta ?? 587))
    setSecurity(smtp.sicurezza ?? "starttls")
    setImapHost(imapOf(item).host ?? "")
  }
  const presetFor = (value: string) => {
    const domain = value.split("@")[1]?.toLowerCase() ?? ""
    return presets?.items.find((i) => domainsOf(i).includes(domain)) ?? null
  }
  const onAddress = (value: string) => {
    setAddress(value)
    const match = presetFor(value)
    // si compila da solo, ma non sovrascrive un server scritto a mano
    if (match && match.id !== preset?.id && (!host || preset))
      applyPreset(match)
  }
  const { data, isError } = useQuery({
    queryKey: [K.mail],
    queryFn: () => ApplicationsService.listMail().then((r) => r.data),
    meta: { errorToast: false }, // l'errore si vede nel riquadro
  })
  const save = useMutation({
    mutationFn: () =>
      ApplicationsService.putMail({
        body: {
          address,
          // indirizzo arrivato prima dei preset (autocompilazione): il server si ricava al salvataggio
          smtp_host: host || smtpOf(presetFor(address)).host || "",
          smtp_port: Number(port) || 587,
          security,
          password,
          imap_host: imapHost || imapOf(presetFor(address)).host || null,
          alerts_folder: folder || "Annunci",
        },
      }),
    onSuccess: () => {
      showSuccessToast("Account email salvato")
      verify.mutate(address) // subito dopo il salvataggio: il badge mostra l'esito
      setPassword("")
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.mail] }),
  })
  const [checks, setChecks] = useState<
    Record<string, { ok: boolean; message: string }>
  >({})
  const verify = useMutation({
    mutationFn: (addr: string) =>
      ApplicationsService.verifyMail({ path: { address: addr } }).then(
        (r) => r.data,
      ),
    onSuccess: (r, addr) => setChecks({ ...checks, [addr]: r }),
    onError: handleError.bind(showErrorToast),
  })
  const [confirming, setConfirming] = useState<string | null>(null)
  const unlink = useMutation({
    mutationFn: (addr: string) =>
      ApplicationsService.deleteMail({ path: { address: addr } }),
    onSuccess: (_, addr) => {
      showSuccessToast(`Posta scollegata: ${addr}`)
      setConfirming(null)
      setChecks(({ [addr]: _gone, ...rest }) => rest)
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.mail] }),
  })
  const gmail = isGmail(address, preset?.id)
  // chiuse di serie; si aprono da sole solo per un indirizzo di un servizio che il catalogo non conosce
  const unknownServer =
    Boolean(presets) &&
    !preset &&
    /@[^@\s]+\.[a-z]{2,}$/i.test(address) &&
    !presetFor(address)
  const test = useMutation({
    mutationFn: (addr: string) =>
      ApplicationsService.testMail({ path: { address: addr } }),
    onSuccess: () => showSuccessToast("Email di prova inviata"),
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Box
      id="collegamenti-email"
      title="Posta per le candidature"
      actions={
        <span className="text-[13px] text-muted-foreground">
          invio e lettura delle risposte
        </span>
      }
      bodyClassName="flex flex-col gap-4 p-4"
    >
      {
        <>
          <p className="text-sm text-muted-foreground">
            Usa una "password per le app" (Gmail, Outlook…), non la password
            normale. Resta cifrata sul tuo PC.
          </p>
          {isError && (
            <p role="alert" className="text-sm text-destructive">
              Non riesco a leggere gli account email.
            </p>
          )}
          {data?.length === 0 && (
            <>
              <p className="text-sm" data-testid="posta-non-collegata">
                Nessuna email collegata: candidature e solleciti non partono da
                SearchJob e le risposte non arrivano qui.
              </p>
              {!gmail && (
                <Steps>
                  <span>
                    Attiva la verifica in due passaggi nelle impostazioni di
                    sicurezza del tuo account email.
                  </span>
                  <span>
                    Crea una password per le app (nome a piacere, es.
                    «SearchJob») e incollala qui sotto con il tuo indirizzo.
                  </span>
                </Steps>
              )}
            </>
          )}
          {(data ?? []).map((a) => (
            <div
              key={a.address}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm"
            >
              <span className="flex flex-col gap-1">
                <span className="flex flex-wrap items-center gap-2">
                  <b>{a.address}</b>
                  {!checks[a.address] ? (
                    <Badge tone="neutral">Salvata</Badge>
                  ) : checks[a.address].ok ? (
                    <Badge tone="success">Collegata</Badge>
                  ) : (
                    <Badge tone="destructive">Non funziona</Badge>
                  )}
                </span>
                <span className="text-[13px] text-muted-foreground">
                  invio da {a.smtp_host}:{a.smtp_port}
                  {a.imap_host
                    ? ` · risposte lette da ${a.imap_host}`
                    : " · risposte non lette (manca il server IMAP)"}
                </span>
              </span>
              <span className="flex gap-2">
                <Button
                  variant="outline"
                  onClick={() => verify.mutate(a.address)}
                  disabled={verify.isPending}
                >
                  {verify.isPending && verify.variables === a.address
                    ? "Verifico invio e lettura…"
                    : "Verifica"}
                </Button>
                <Button
                  variant="outline"
                  onClick={() => test.mutate(a.address)}
                  disabled={test.isPending}
                >
                  Invia prova
                </Button>
                <Button
                  variant="outline"
                  onClick={() => setConfirming(a.address)}
                  disabled={unlink.isPending}
                >
                  Scollega
                </Button>
              </span>
              {confirming === a.address && (
                <div
                  role="alert"
                  className="flex w-full flex-wrap items-center justify-between gap-2 rounded-md border border-destructive/40 bg-destructive/5 p-3"
                >
                  <span>
                    <b>Scollegare {a.address}?</b> Cancello l'account e la
                    password salvata: candidature e solleciti non partono più da
                    SearchJob e le risposte non arrivano qui. Per rimetterla
                    serve la password per le app.
                  </span>
                  <span className="flex gap-2">
                    <Button
                      variant="destructive"
                      onClick={() => unlink.mutate(a.address)}
                      disabled={unlink.isPending}
                    >
                      Sì, scollega
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => setConfirming(null)}
                    >
                      Annulla
                    </Button>
                  </span>
                </div>
              )}
              {checks[a.address] && (
                <p
                  data-testid="esito-email"
                  className={`w-full ${checks[a.address].ok ? "text-success" : "text-destructive"}`}
                >
                  {checks[a.address].ok ? "✓ " : "✗ "}
                  {checks[a.address].message}
                </p>
              )}
            </div>
          ))}
          <form
            className="grid gap-3 sm:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault()
              save.mutate()
            }}
          >
            <div className="flex flex-col gap-1">
              <Label htmlFor="m-addr">Indirizzo email</Label>
              <Input
                id="m-addr"
                type="email"
                value={address}
                onChange={(e) => onAddress(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1">
              <Label htmlFor="m-preset">Servizio email</Label>
              <CatalogPicker
                id="m-preset"
                type="preset_email"
                allowCustom={false}
                placeholder="Gmail, Outlook, Libero…"
                value={preset ? [{ id: preset.id, label: preset.label }] : []}
                onChange={(_, item) => applyPreset(item ?? null)}
              />
              {typeof preset?.data?.avvertenze === "string" && (
                <span className="text-xs text-muted-foreground">
                  {preset.data.avvertenze}
                </span>
              )}
            </div>
            {gmail && (
              <div className="sm:col-span-2">
                <GmailGuide />
              </div>
            )}
            <div className="flex flex-col gap-1">
              <Label htmlFor="m-pass">
                {gmail
                  ? "Password per le app (16 lettere)"
                  : "Password per le app"}
              </Label>
              <Input
                id="m-pass"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <details
              className="rounded-md border p-2 sm:col-span-2"
              open={unknownServer || undefined}
            >
              <summary className="cursor-pointer text-sm font-medium">
                Impostazioni manuali (server e porta)
              </summary>
              <div className="mt-2 grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <Label htmlFor="m-host">
                    Server SMTP (si compila da solo per i servizi noti)
                  </Label>
                  <Input
                    id="m-host"
                    value={host}
                    onChange={(e) => setHost(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <Label htmlFor="m-port">Porta</Label>
                  <Input
                    id="m-port"
                    inputMode="numeric"
                    value={port}
                    onChange={(e) => setPort(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <Label htmlFor="m-folder">
                    Cartella o etichetta degli avvisi di lavoro
                  </Label>
                  <Input
                    id="m-folder"
                    value={folder}
                    onChange={(e) => setFolder(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <Label htmlFor="m-imap">Server IMAP (facoltativo)</Label>
                  <Input
                    id="m-imap"
                    value={imapHost}
                    onChange={(e) => setImapHost(e.target.value)}
                  />
                </div>
              </div>
            </details>
            <p className="text-sm text-muted-foreground sm:col-span-2">
              Crea nella tua email un filtro che sposta gli avvisi di LinkedIn e
              Indeed in questa cartella: SearchJob la legge senza segnare nulla
              come letto. Poi attiva la fonte «Avvisi email» nella pagina
              Annunci.
            </p>
            <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
              <Button
                type="submit"
                className="w-fit" // in una griglia si allargava a tutta la colonna (G31)
                disabled={!address || !password || save.isPending}
                aria-describedby={
                  mailAccountHint(address, password)
                    ? "account-hint"
                    : undefined
                }
              >
                Verifica e collega
              </Button>
              <DisabledHint
                id="account-hint"
                reason={mailAccountHint(address, password)}
              />
            </div>
          </form>
          <p
            className="border-t border-row-divider pt-3 text-[13px] text-muted-foreground"
            data-testid="posta-nota"
          >
            Anche senza posta collegata funziona: preparo il testo, lo copi e lo
            invii tu dal tuo programma di posta. La password per le app, se la
            colleghi, resta cifrata sul PC.
          </p>
        </>
      }
    </Box>
  )
}
