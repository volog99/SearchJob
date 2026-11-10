import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { ApplicationsService, type CatalogItem } from "@/client"
import CatalogPicker from "@/components/Common/CatalogPicker"
import { catalogQuery } from "@/components/Common/catalogQuery"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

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
  const { data } = useQuery({
    queryKey: ["mail"],
    queryFn: () => ApplicationsService.listMail().then((r) => r.data),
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
      setPassword("")
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["mail"] }),
  })
  const test = useMutation({
    mutationFn: (addr: string) =>
      ApplicationsService.testMail({ path: { address: addr } }),
    onSuccess: () => showSuccessToast("Email di prova inviata"),
    onError: handleError.bind(showErrorToast),
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>Email per le candidature</CardTitle>
        <p className="text-sm text-muted-foreground">
          Usa una "password per le app" (Gmail, Outlook…), non la password
          normale. Resta cifrata sul tuo PC.
        </p>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {(data ?? []).map((a) => (
          <div
            key={a.address}
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm"
          >
            <span>
              <b>{a.address}</b> · {a.smtp_host}:{a.smtp_port}
            </span>
            <Button
              variant="outline"
              onClick={() => test.mutate(a.address)}
              disabled={test.isPending}
            >
              Invia prova
            </Button>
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
          <div className="flex flex-col gap-1">
            <Label htmlFor="m-pass">Password per le app</Label>
            <Input
              id="m-pass"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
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
          <p className="text-sm text-muted-foreground sm:col-span-2">
            Crea nella tua email un filtro che sposta gli avvisi di LinkedIn,
            Indeed e InfoJobs in questa cartella: SearchJob la legge senza
            segnare nulla come letto. Poi attiva la fonte «Avvisi email» nella
            pagina Annunci.
          </p>
          <Button
            type="submit"
            className="self-start"
            disabled={!address || !password || save.isPending}
          >
            Salva account
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
