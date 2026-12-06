// Finestra «Aggiungi» (ridisegno R8, spec §3.6): quattro schede. Link e Testo analizzano un annuncio, Foto lo legge
// dall'immagine (sul PC), «Candidatura fatta fuori» segna una candidatura che l'utente ha già fatto altrove.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Loader2, Plus } from "lucide-react"
import { useRef, useState } from "react"

import { ApplicationsService, JobsService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { jobInputHint } from "@/components/Common/disabledReasons"
import { Alert, AlertAction, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import useCustomToast from "@/hooks/useCustomToast"
import { romeDay } from "@/lib/dates"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

export type AddTab = "link" | "testo" | "foto" | "fuori"

const CHANNELS = [
  ["passaparola", "Passaparola"],
  ["agenzia", "Agenzia"],
  ["di_persona", "Di persona"],
  ["telefono", "Telefono"],
  ["email", "Email"],
  ["sito", "Sito"],
] as const
type Channel = (typeof CHANNELS)[number][0]

/** Il motivo per cui «Salva la candidatura» non è ancora attivo, o null. */
export function outsideHint(title: string, company: string, channel: string) {
  if (!(title.trim() || company.trim()))
    return "Scrivi almeno l'azienda o la mansione."
  if (!channel) return "Scegli come ti sei candidato."
  return null
}

function OutsideForm({
  profileId,
  onDone,
}: {
  profileId: string
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const today = romeDay(new Date())
  const [company, setCompany] = useState("")
  const [title, setTitle] = useState("")
  const [channel, setChannel] = useState<Channel | "">("")
  const [day, setDay] = useState(today)
  const [note, setNote] = useState("")
  const save = useMutation({
    mutationFn: () =>
      ApplicationsService.addOutside({
        path: { profile_id: profileId },
        body: {
          title,
          company,
          channel: channel as Channel,
          day,
          note: note.trim() || null,
        },
      }),
    meta: { errorToast: false }, // l'errore si vede nella finestra
    onSuccess: () => {
      showSuccessToast("Candidatura segnata: la trovi tra le Candidature")
      onDone()
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: [K.applications, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.journal, profileId] })
      queryClient.invalidateQueries({ queryKey: [K.dashboard, profileId] })
    },
  })
  const hint = outsideHint(title, company, channel)
  const future = day > today
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (!hint && !future && !save.isPending) save.mutate()
      }}
    >
      <p className="text-sm text-muted-foreground">
        Di persona, al telefono, con un'agenzia o per passaparola: la segno tra
        le candidature e va nel Registro delle attività. Per queste non preparo
        solleciti da solo.
      </p>
      <div className="grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-1">
          <Label htmlFor="fuori-azienda">Azienda</Label>
          <Input
            id="fuori-azienda"
            placeholder="Es. Magazzini Generali Reno"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="fuori-mansione">Mansione</Label>
          <Input
            id="fuori-mansione"
            placeholder="Es. Magazziniere"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>
      </div>
      <div className="flex flex-col gap-1">
        <span id="fuori-canale" className="text-sm font-medium">
          Canale
        </span>
        <div
          role="radiogroup"
          aria-labelledby="fuori-canale"
          className="flex flex-wrap gap-2"
        >
          {CHANNELS.map(([value, label]) => (
            <Button
              key={value}
              type="button"
              role="radio"
              aria-checked={channel === value}
              variant={channel === value ? "default" : "outline"}
              size="sm"
              onClick={() => setChannel(channel === value ? "" : value)}
            >
              {label}
            </Button>
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="fuori-data">Data</Label>
        <Input
          id="fuori-data"
          type="date"
          lang="it"
          className="w-44"
          min="2015-01-01"
          max={today}
          value={day}
          aria-invalid={future}
          onChange={(e) => setDay(e.target.value)}
        />
        {future && (
          <span className="text-xs text-destructive" role="alert">
            La data è dopo oggi: scrivi quando l'hai fatta.
          </span>
        )}
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="fuori-nota">Nota (facoltativa)</Label>
        <textarea
          id="fuori-nota"
          rows={2}
          maxLength={2000}
          placeholder="Es. Mi ha segnalato Anna, richiamare lunedì"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className="border-input bg-background min-h-16 w-full rounded-md border px-3 py-2 text-sm"
        />
      </div>
      {save.isError && (
        <Alert variant="destructive">
          <AlertDescription>{errorText(save.error)}</AlertDescription>
        </Alert>
      )}
      <Button
        type="submit"
        className="self-end"
        disabled={Boolean(hint) || future || save.isPending}
        aria-describedby={hint ? "fuori-hint" : undefined}
      >
        {save.isPending ? "Salvo…" : "Salva la candidatura"}
      </Button>
      <DisabledHint id="fuori-hint" reason={hint} />
    </form>
  )
}

function PhotoForm({
  profileId,
  onDone,
}: {
  profileId: string
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const input = useRef<HTMLInputElement>(null)
  const [step, setStep] = useState<"leggo" | "analizzo" | null>(null)
  const [lastFile, setLastFile] = useState<File | null>(null)
  const read = useMutation({
    // `cloud`: solo dopo il clic su «Mandala al cloud», ogni volta (errore R8-7: la foto di norma resta sul PC)
    mutationFn: async ({ file, cloud }: { file: File; cloud?: boolean }) => {
      setStep("leggo")
      setLastFile(file)
      const res = await JobsService.addJobPhoto({
        path: { profile_id: profileId },
        query: cloud ? { cloud: true } : undefined,
        body: { file },
      })
      setStep("analizzo")
      await waitTask(res.data.id ?? "", { label: "L'analisi" })
    },
    meta: { errorToast: false },
    onSuccess: () => {
      showSuccessToast("Annuncio analizzato")
      onDone()
    },
    onSettled: () => {
      setStep(null)
      queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] })
    },
  })
  const needsCloudOk =
    (read.error as { response?: { status?: number } } | null)?.response
      ?.status === 409
  return (
    <div className="flex flex-col items-start gap-3">
      <p className="text-sm text-muted-foreground">
        Foto di un cartello, di un volantino o di una pagina di giornale. La
        leggo sul tuo PC, poi la valuto come gli altri annunci. Non esce dal PC
        senza il tuo ok.
      </p>
      <input
        ref={input}
        id="job-photo"
        type="file"
        accept="image/*"
        className="sr-only"
        aria-label="Foto dell'annuncio"
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = "" // la stessa foto si può scegliere di nuovo dopo un errore
          if (file) read.mutate({ file })
        }}
      />
      <Button
        type="button"
        variant="secondary"
        disabled={read.isPending}
        onClick={() => input.current?.click()}
      >
        Scegli la foto
      </Button>
      {step && (
        <p className="flex items-center gap-2 text-sm" role="status">
          <Loader2
            className="size-4 animate-spin text-primary"
            aria-hidden="true"
          />
          {step === "leggo" ? "Leggo la foto…" : "Analisi in corso…"}
        </p>
      )}
      {read.isError && (
        <Alert variant={needsCloudOk ? "warning" : "destructive"}>
          <AlertDescription>{errorText(read.error)}</AlertDescription>
          {needsCloudOk && lastFile && (
            <AlertAction>
              <Button
                type="button"
                variant="outline"
                disabled={read.isPending}
                onClick={() => read.mutate({ file: lastFile, cloud: true })}
              >
                Sì, mandala al cloud questa volta
              </Button>
            </AlertAction>
          )}
        </Alert>
      )}
    </div>
  )
}

export default function AddJobDialog({
  profileId,
  label = "Aggiungi",
  initialTab = "link",
}: {
  profileId: string
  label?: string
  initialTab?: AddTab
}) {
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState<AddTab>(initialTab)
  const [url, setUrl] = useState("")
  const [text, setText] = useState("")
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const add = useMutation({
    mutationFn: async () => {
      const res = await JobsService.addJob({
        path: { profile_id: profileId },
        body:
          tab === "link"
            ? { url: url || null, text: null }
            : { url: null, text: text || null },
      })
      await waitTask(res.data.id ?? "", { label: "L'analisi" })
    },
    onSuccess: () => {
      showSuccessToast("Annuncio analizzato")
      setUrl("")
      setText("")
      setOpen(false)
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.jobs, profileId] }),
  })
  const value = tab === "link" ? url : ""
  const hint = jobInputHint(value, tab === "testo" ? text : "")
  const close = () => setOpen(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="secondary">
          <Plus className="size-4" aria-hidden="true" />
          {label}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Aggiungi un annuncio o una candidatura</DialogTitle>
          <DialogDescription>
            Trovati fuori da SearchJob: tutto entra nel Registro delle attività.
          </DialogDescription>
        </DialogHeader>
        <Tabs
          variant="underline"
          value={tab}
          onValueChange={(v) => setTab(v as AddTab)}
        >
          <TabsList aria-label="Che cosa aggiungi">
            <TabsTrigger value="link">Link</TabsTrigger>
            <TabsTrigger value="testo">Testo</TabsTrigger>
            <TabsTrigger value="foto">Foto</TabsTrigger>
            <TabsTrigger value="fuori">Candidatura fatta fuori</TabsTrigger>
          </TabsList>
          {(["link", "testo"] as const).map((which) => (
            <TabsContent key={which} value={which}>
              <form
                className="flex flex-col gap-3 pt-2"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (!hint) add.mutate()
                }}
              >
                {which === "link" ? (
                  <div className="flex flex-col gap-1">
                    <Label htmlFor="job-url">Indirizzo dell'annuncio</Label>
                    <Input
                      id="job-url"
                      type="url"
                      placeholder="https://…"
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                    />
                    <p className="text-xs text-muted-foreground">
                      Lo leggo come le altre fonti. LinkedIn da un link non si
                      lascia leggere: copia il testo in «Testo», oppure usa il
                      pulsante «Aggiungi a SearchJob» del browser.
                    </p>
                  </div>
                ) : (
                  <div className="flex flex-col gap-1">
                    <Label htmlFor="job-text">Testo dell'annuncio</Label>
                    <textarea
                      id="job-text"
                      className="min-h-28 rounded-[6px] border bg-background p-2 text-sm"
                      placeholder="Incolla il testo copiato da un sito, da un gruppo o da un messaggio"
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                    />
                    <p className="text-xs text-muted-foreground">
                      Prima di mandarlo all'AI tolgo nomi, telefoni ed email.
                    </p>
                  </div>
                )}
                <Button
                  type="submit"
                  className="self-start"
                  disabled={add.isPending || Boolean(hint)}
                  aria-describedby={hint ? "job-hint" : undefined}
                >
                  {add.isPending ? "Analisi in corso…" : "Analizza annuncio"}
                </Button>
                <DisabledHint id="job-hint" reason={hint} />
              </form>
            </TabsContent>
          ))}
          <TabsContent value="foto" className="pt-2">
            <PhotoForm profileId={profileId} onDone={close} />
          </TabsContent>
          <TabsContent value="fuori" className="pt-2">
            <OutsideForm profileId={profileId} onDone={close} />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  )
}
