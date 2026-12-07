// Profilo dall'archivio LinkedIn o da un CV Europass (spec C §2.4, T13): anteprima con una casella per voce,
// i doppioni non si ripetono e un dato già presente cambia solo spuntando «sostituisce». Più l'export Europass.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { toast } from "sonner"

import {
  DocumentsService,
  type ImportPreviewItem,
  type ImportPreviewOut,
  ProfilesService,
} from "@/client"
import FilePicker from "@/components/Common/FilePicker"
import ConnectionsImport, {
  leftBehind,
} from "@/components/Profile/ConnectionsImport"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import useCustomToast from "@/hooks/useCustomToast"
import { runDownload, saveBlob } from "@/lib/download"
import { refreshProfile } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const SECTION: Record<string, string> = {
  basics: "Dati personali",
  work: "Esperienze",
  education: "Istruzione",
  skills: "Competenze",
  languages: "Lingue",
  certificates: "Certificazioni",
  patenti: "Patenti",
  attestati: "Attestati",
}

const FIELD: Record<string, string> = {
  name: "Nome",
  label: "Titolo",
  email: "Email",
  phone: "Telefono",
  url: "Sito",
  summary: "Presentazione",
  birthDate: "Data di nascita",
  location: "Indirizzo",
}

const FORMAT: Record<string, string> = {
  linkedin: "archivio LinkedIn",
  europass: "CV Europass",
  edc: "file della credenziale europea",
}

/** Testo breve di una voce: elenchi e indirizzo appiattiti; i dati personali col nome del campo. */
export function itemText(value: Record<string, unknown>, path = ""): string {
  const flat = (v: unknown): string =>
    Array.isArray(v)
      ? v.map(flat).filter(Boolean).join(", ")
      : v && typeof v === "object"
        ? Object.values(v).map(flat).filter(Boolean).join(", ")
        : v == null
          ? ""
          : String(v)
  return Object.entries(value)
    .map(([k, v]) =>
      path === "basics" && FIELD[k] ? `${FIELD[k]}: ${flat(v)}` : flat(v),
    )
    .filter((s) => s && !s.endsWith(": "))
    .join(" · ")
}

/** Voci spuntate all'apertura: solo le nuove; un conflitto o un doppione no. */
export function defaultChosen(items: ImportPreviewItem[]) {
  return new Set(items.flatMap((it, i) => (it.status === "nuovo" ? [i] : [])))
}

/** Voci da salvare: mai i doppioni; un conflitto spuntato è la conferma di sostituire. */
export function choicesFrom(items: ImportPreviewItem[], chosen: Set<number>) {
  return items
    .filter((it, i) => chosen.has(i) && it.status !== "doppione")
    .map((it) => ({
      path: it.path,
      value: it.value,
      replace: it.status === "conflitto",
    }))
}

function Row({
  item,
  checked,
  onChange,
}: {
  item: ImportPreviewItem
  checked: boolean
  onChange: (on: boolean) => void
}) {
  const duplicate = item.status === "doppione"
  const id = `voce-${item.path}-${itemText(item.value, item.path)}`
  return (
    <li className="flex items-start gap-3" data-testid="voce-importazione">
      <Checkbox
        id={id}
        checked={checked}
        disabled={duplicate}
        onCheckedChange={(v) => onChange(v === true)}
        className="mt-1"
      />
      <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
        <span className="break-words">{itemText(item.value, item.path)}</span>
        {duplicate && (
          <span className="text-muted-foreground text-sm">già presente</span>
        )}
        {item.status === "conflitto" && (
          <span className="text-warning text-sm">
            sostituisce: {itemText(item.current ?? {}, item.path)}
          </span>
        )}
      </label>
    </li>
  )
}

function Preview({
  profileId,
  preview,
  file,
  onDone,
  onConnectionsAdded,
}: {
  profileId: string
  preview: ImportPreviewOut
  file?: File
  onDone: () => void
  onConnectionsAdded: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const items = preview.items ?? []
  // Le voci nuove partono spuntate; un conflitto solo se l'utente lo sceglie.
  const [chosen, setChosen] = useState(() => defaultChosen(items))
  const apply = useMutation({
    mutationFn: () =>
      ProfilesService.applyImport({
        path: { profile_id: profileId },
        body: {
          format: preview.format === "europass" ? "europass" : "linkedin",
          choices: choicesFrom(items, chosen),
        },
      }),
    onSuccess: async ({ data }) => {
      const s = data.summary
      showSuccessToast(
        `Voci aggiunte: ${s.added ?? 0}, sostituite: ${s.replaced ?? 0}`,
      )
      await refreshProfile(queryClient, profileId)
      onDone()
    },
    onError: handleError.bind(showErrorToast),
  })
  const sections = Object.keys(SECTION).filter((s) =>
    items.some((it) => it.path === s),
  )
  const connections = preview.connections
  const onlyConnections = items.length === 0 && Boolean(connections)
  return (
    <>
      {(preview.notes ?? []).length > 0 && (
        <ul className="text-muted-foreground text-sm">
          {preview.notes?.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      {onlyConnections ? null : items.length === 0 ? (
        <p>Nel file non ci sono dati da portare nel profilo.</p>
      ) : (
        <div className="flex max-h-[50vh] flex-col gap-4 overflow-y-auto">
          {sections.map((section) => (
            <section key={section} className="flex flex-col gap-2">
              <h3 className="font-semibold">{SECTION[section]}</h3>
              <ul className="flex flex-col gap-2">
                {items.map((it, i) =>
                  it.path === section ? (
                    <Row
                      key={`${section}-${i}`}
                      item={it}
                      checked={chosen.has(i)}
                      onChange={(on) =>
                        setChosen((prev) => {
                          const next = new Set(prev)
                          if (on) next.add(i)
                          else next.delete(i)
                          return next
                        })
                      }
                    />
                  ) : null,
                )}
              </ul>
            </section>
          ))}
        </div>
      )}
      {connections && file && (
        <ConnectionsImport
          profileId={profileId}
          file={file}
          connections={connections}
          onAdded={onConnectionsAdded}
          onClose={onDone}
        />
      )}
      {!onlyConnections && (
        <DialogFooter>
          <Button
            onClick={() => apply.mutate()}
            disabled={chosen.size === 0 || apply.isPending}
          >
            Importa {chosen.size} {chosen.size === 1 ? "voce" : "voci"}
          </Button>
        </DialogFooter>
      )}
    </>
  )
}

/** Credenziale EDC: l'anteprima non salva; con la conferma il file va nei Documenti con la loro rotta. */
function SaveCredential({
  profileId,
  file,
  onDone,
}: {
  profileId: string
  file: File
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const save = useMutation({
    mutationFn: () =>
      DocumentsService.uploadDocuments({
        path: { profile_id: profileId },
        body: { files: [file] },
      }),
    onSuccess: async () => {
      showSuccessToast("Credenziale digitale europea salvata nei Documenti")
      await refreshProfile(queryClient, profileId)
      onDone()
    },
    onError: handleError.bind(showErrorToast),
  })
  return (
    <DialogFooter>
      <Button onClick={() => save.mutate()} disabled={save.isPending}>
        Salva nei Documenti
      </Button>
    </DialogFooter>
  )
}

export function exportEuropass(profileId: string) {
  return runDownload(`europass:${profileId}`, async () => {
    const res = await ProfilesService.exportEuropass({
      path: { profile_id: profileId },
      responseType: "blob",
    })
    saveBlob(res.data, "CV_Europass.xml")
  })
}

export default function ImportDialog({ profileId }: { profileId: string }) {
  const [open, setOpen] = useState(false)
  const [preview, setPreview] = useState<ImportPreviewOut>()
  const [file, setFile] = useState<File>()
  const { showErrorToast } = useCustomToast()
  const read = useMutation({
    mutationFn: (file: File) =>
      ProfilesService.previewImport({
        path: { profile_id: profileId },
        body: { file },
      }),
    onSuccess: ({ data }, file) => {
      setFile(file)
      setPreview(data)
    },
    onError: handleError.bind(showErrorToast),
  })
  const [added, setAdded] = useState(false) // connessioni di LinkedIn aggiunte alla rubrica
  const close = () => {
    const note = leftBehind(preview?.connections, added)
    if (note) toast.info(note) // chiudere senza aggiungerle: si dice, non si perde in silenzio
    setOpen(false)
    setPreview(undefined)
    setFile(undefined)
    setAdded(false)
  }
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => setOpen(true)}>
          Importa da LinkedIn o Europass
        </Button>
        <Button variant="outline" onClick={() => exportEuropass(profileId)}>
          Esporta in formato Europass (XML)
        </Button>
      </div>
      <Dialog open={open} onOpenChange={(o) => (o ? setOpen(true) : close())}>
        <DialogContent className="sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              {preview
                ? `Dati trovati nel ${FORMAT[preview.format] ?? "file"}`
                : "Importa da LinkedIn o Europass"}
            </DialogTitle>
            <DialogDescription>
              {preview
                ? "Scegli cosa portare nel profilo. Nulla cambia senza la tua conferma."
                : "Niente AI e nessun accesso a LinkedIn: si legge solo il file che scegli."}
            </DialogDescription>
          </DialogHeader>
          {preview?.format === "edc" && file ? (
            <>
              <p>{preview.notes?.[0]}</p>
              <SaveCredential
                profileId={profileId}
                file={file}
                onDone={close}
              />
            </>
          ) : preview ? (
            <Preview
              profileId={profileId}
              preview={preview}
              file={file}
              onDone={close}
              onConnectionsAdded={() => setAdded(true)}
            />
          ) : (
            <div className="flex flex-col gap-3">
              <ul className="list-disc pl-5 text-sm">
                <li>
                  LinkedIn: Impostazioni → Privacy dei dati → Scarica i tuoi
                  dati. Carica lo ZIP che ricevi per email. Le connessioni
                  (Connections.csv, anche da solo) si possono aggiungere ai
                  Contatti.
                </li>
                <li>
                  Europass: il CV salvato dall'editor Europass, in XML o PDF
                  (anche il vecchio formato XML o JSON).
                </li>
                <li>Credenziale digitale europea (JSON): va nei Documenti.</li>
              </ul>
              <FilePicker
                label="File da importare"
                accept=".zip,.csv,.xml,.pdf,.json,.jsonld"
                disabled={read.isPending}
                onFile={(file) => read.mutate(file)}
              />
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
