import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useRef, useState } from "react"
import { toast } from "sonner"

import { BackupService, UsersService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { backupHint } from "@/components/Common/disabledReasons"
import FilePicker from "@/components/Common/FilePicker"
import { profileLabel } from "@/components/Common/profileManage"
import { radioKeyHandler } from "@/components/Common/radioKeys"
import SaveIndicator from "@/components/Common/SaveIndicator"
import SaveFromSite from "@/components/Settings/SaveFromSite"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import { askBeforeClose, setAskBeforeClose } from "@/lib/confirmClose"
import {
  DATE_FORMATS,
  type DateFormat,
  readDateFormat,
  saveDateFormat,
} from "@/lib/dateFormat"
import { romeDay } from "@/lib/dates"
import { saveBlob } from "@/lib/download"
import { K } from "@/lib/queryKeys"
import { setShortcutsEnabled, shortcutsEnabled } from "@/lib/shortcuts"
import {
  readTextSize,
  saveTextSize,
  TEXT_SIZES,
  type TextSize,
} from "@/lib/textSize"
import { SettingsGroup } from "./SettingsGroup"
import { errorReason, useAppSettings } from "./useAppSettings"

/** Backup: crea ora (scaricato, cifrato con una password) e ripristina (solo amministratore). */
function Backup({ admin }: { admin: boolean }) {
  const [password, setPassword] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const restoring = useRef(false)
  const create = useMutation({
    mutationFn: () =>
      BackupService.createBackup({
        body: { password },
        parseAs: "blob",
      } as never).then((r) => r.data as unknown as Blob),
    onSuccess: (blob) => {
      // il link resta valido finché il browser avvia lo scaricamento (F14); data nel giorno di Roma
      saveBlob(
        blob,
        `searchjob-backup-${romeDay(new Date()).replace(/-/g, "")}.sjbak`,
      )
      setMessage("Backup scaricato.")
    },
    onError: (err) => setMessage(`Backup non riuscito: ${errorReason(err)}`),
  })
  const restore = useMutation({
    mutationFn: () =>
      BackupService.restore({ body: { file: file as File, password } }),
    onSuccess: () =>
      setMessage("Ripristino fatto. Ricarica la pagina per vedere i dati."),
    onError: (err) =>
      setMessage(`Ripristino non riuscito: ${errorReason(err)}`),
    onSettled: () => {
      restoring.current = false
    },
  })
  if (!admin)
    return (
      <p className="text-sm text-muted-foreground">
        Il backup lo fa l'amministratore.
      </p>
    )
  const hint = backupHint(password, Boolean(file))
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <Label htmlFor="backup-password">Password del backup</Label>
        <Input
          id="backup-password"
          type="password"
          className="w-60"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          aria-describedby="backup-password-help"
        />
        <span
          id="backup-password-help"
          className="text-xs text-muted-foreground"
        >
          Sceglila adesso e conservala: il file è cifrato con questa password e
          contiene anche le chiavi della cassaforte e quelle dei collegamenti
          (fonti e AI). Per ripristinare su un altro computer basta lei.
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          disabled={!password || create.isPending}
          aria-describedby={hint ? "backup-hint" : undefined}
          onClick={() => create.mutate()}
        >
          {create.isPending ? "Creo il backup…" : "Crea backup ora"}
        </Button>
        <FilePicker label="File di backup" accept=".sjbak" onFile={setFile} />
        <Button
          variant="outline"
          disabled={!password || !file || restore.isPending}
          aria-describedby={hint ? "backup-hint" : undefined}
          onClick={() => setConfirming(true)}
        >
          Ripristina
        </Button>
      </div>
      <DisabledHint id="backup-hint" reason={hint} />
      <Dialog open={confirming} onOpenChange={setConfirming}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Ripristinare il backup?</DialogTitle>
            <DialogDescription>
              Sostituisce tutti i dati attuali con quelli del file: profili,
              candidature, documenti, chiavi e impostazioni. Quello che hai
              fatto dopo il backup va perso.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline">Annulla</Button>
            </DialogClose>
            <Button
              variant="destructive"
              disabled={restore.isPending}
              onClick={() => {
                if (restoring.current) return // regola 51
                restoring.current = true
                setConfirming(false)
                restore.mutate()
              }}
            >
              Ripristina
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {message && <output className="text-sm">{message}</output>}
    </div>
  )
}

/** Scorciatoie da tastiera (spec 2026-11-11 §5.1): accese di serie, la scelta resta in questo browser. */
function ShortcutsToggle() {
  const [on, setOn] = useState(shortcutsEnabled)
  return (
    <label className="flex items-start gap-2 text-sm">
      <input
        type="checkbox"
        className="mt-0.5 size-4"
        checked={on}
        onChange={(e) => {
          setShortcutsEnabled(e.target.checked)
          setOn(e.target.checked)
        }}
      />
      <span className="flex flex-col gap-0.5">
        <span className="font-medium">Scorciatoie da tastiera</span>
        <span className="text-xs text-muted-foreground">
          «g» poi una lettera per le pagine, «/» per cercare, «?» per l'elenco.
          Ctrl K resta sempre attivo.
        </span>
      </span>
    </label>
  )
}

function ActiveProfile() {
  const { profiles, active } = useActiveProfile()
  if (profiles.length === 0) return null
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-medium">Profilo attivo</span>
      <select
        id="profilo-in-uso"
        aria-label="Profilo in uso"
        className="h-9 w-full max-w-md cursor-pointer rounded-md border bg-background px-2 text-sm"
        value={active?.id ?? ""}
        onChange={(e) => {
          const next = profiles.find((p) => p.id === e.target.value)
          const before = active
          setActiveProfile(e.target.value)
          toast(`Profilo: ${profileLabel(before)} → ${profileLabel(next)}`, {
            action: {
              label: "Annulla",
              onClick: () => before?.id && setActiveProfile(before.id),
            },
          })
        }}
      >
        {profiles.map((p) => (
          <option key={p.id} value={p.id ?? ""}>
            {profileLabel(p)}
          </option>
        ))}
      </select>
      <span className="text-xs text-muted-foreground">
        Con questo profilo cerchi e ti candidi; si cambia anche dalla barra
        laterale.
      </span>
    </div>
  )
}

/** Il valore a cui torna «Annulla»: «Riprova» ripete lo stesso salvataggio e non lo sovrascrive. */
export function previousAfterChange(
  previous: DateFormat | null,
  current: DateFormat,
  retry: boolean,
): DateFormat | null {
  return retry ? previous : current
}

/** Come si scrivono le date in tutta l'app, per ogni utente: si salva sul server e vale in ogni browser. */
function DateFormatPicker() {
  const [format, setFormat] = useState<DateFormat>(readDateFormat)
  const [previous, setPrevious] = useState<DateFormat | null>(null)
  const [savedAt, setSavedAt] = useState<Date | null>(null)
  const queryClient = useQueryClient()
  const save = useMutation({
    mutationFn: (next: DateFormat) =>
      UsersService.updateUserMe({ body: { date_format: next } }),
    onSuccess: () => {
      setSavedAt(new Date())
      queryClient.invalidateQueries({ queryKey: [K.currentUser] })
    },
    onError: (_e, _next, rollback) => {
      // il server non l'ha salvato: l'elenco torna com'era, senza far credere il contrario
      const back = rollback as DateFormat | undefined
      if (back) {
        saveDateFormat(back)
        setFormat(back)
      }
      toast.error("Il formato non si è salvato: riprova.")
    },
    onMutate: () => format,
  })
  const change = (next: DateFormat, retry = false) => {
    setPrevious((p) => previousAfterChange(p, format, retry))
    saveDateFormat(next)
    setFormat(next)
    save.mutate(next)
  }
  const status = save.isPending
    ? "saving"
    : save.isError
      ? "error"
      : save.isSuccess
        ? "saved"
        : "idle"
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="formato-date">Formato delle date</Label>
      <select
        id="formato-date"
        className="h-9 w-full max-w-md cursor-pointer rounded-md border bg-background px-2 text-sm"
        value={format}
        onChange={(e) => change(e.target.value as DateFormat)}
      >
        {DATE_FORMATS.map((f) => (
          <option key={f.id} value={f.id}>
            {f.label}
          </option>
        ))}
      </select>
      <span className="text-xs text-muted-foreground">
        Vale da subito nelle pagine che apri, ed è il tuo in ogni browser.
      </span>
      <SaveIndicator
        status={status}
        savedAt={savedAt}
        onRetry={() => change(save.variables ?? format, true)}
        onUndo={
          previous && previous !== format ? () => change(previous) : undefined
        }
      >
        Si salva da solo
      </SaveIndicator>
    </div>
  )
}

function AskBeforeClose() {
  const [on, setOn] = useState(askBeforeClose)
  return (
    <label className="flex items-start gap-2 text-sm">
      <input
        type="checkbox"
        className="mt-0.5 size-4"
        checked={on}
        onChange={(e) => {
          setAskBeforeClose(e.target.checked)
          setOn(e.target.checked)
        }}
      />
      <span className="flex flex-col gap-0.5">
        <span className="font-medium">Chiedi prima di chiudere</span>
        <span className="text-xs text-muted-foreground">
          Il browser chiede conferma prima di chiudere SearchJob. Vale solo per
          questo browser.
        </span>
      </span>
    </label>
  )
}

/** Dimensione del testo (F50): tre scelte, vale subito e per questo utente. */
function TextSizePicker() {
  const { user } = useAuth()
  const [size, setSize] = useState<TextSize>(() => readTextSize(user?.id))
  const choose = (i: number) => {
    const next = TEXT_SIZES[i].id
    setSize(next)
    saveTextSize(user?.id, next)
  }
  const current = TEXT_SIZES.findIndex((s) => s.id === size)
  return (
    <div className="flex flex-col gap-1.5">
      <span id="testo-etichetta" className="text-sm font-medium">
        Dimensione del testo
      </span>
      <div
        role="radiogroup"
        aria-labelledby="testo-etichetta"
        className="bg-background grid w-full max-w-md grid-cols-3 gap-0.5 rounded-[9px] p-[3px] shadow-seg"
      >
        {TEXT_SIZES.map((s, i) => (
          // biome-ignore lint/a11y/useSemanticElements: gruppo di pulsanti «radio» ARIA con frecce
          <button
            key={s.id}
            type="button"
            role="radio"
            aria-checked={i === current}
            tabIndex={i === current ? 0 : -1}
            onClick={() => choose(i)}
            onKeyDown={radioKeyHandler(i, TEXT_SIZES.length, choose)}
            className={`min-h-9 cursor-pointer rounded-md px-2 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none ${
              i === current
                ? "bg-surface-3 text-foreground shadow-pick"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>
      <span className="text-xs text-muted-foreground">
        Ingrandisce tutta l'app subito; la scelta vale per il tuo account.
      </span>
    </div>
  )
}

export default function GeneralSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  return (
    <>
      <SettingsGroup
        section="generale"
        group="Profilo e chiusura"
        admin={admin}
        data={data}
        save={save}
      >
        <ActiveProfile />
        <AskBeforeClose />
      </SettingsGroup>
      <SettingsGroup
        section="generale"
        group="Aspetto"
        admin={admin}
        data={data}
        save={save}
      >
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">Lingua</span>
          <span className="text-sm">Italiano</span>
          <span className="text-xs text-muted-foreground">
            Per ora l'app è solo in italiano.
          </span>
        </div>
        <DateFormatPicker />
        <SaveFromSite />
      </SettingsGroup>
      <SettingsGroup
        section="generale"
        group="Leggibilità e tastiera"
        admin={admin}
        data={data}
        save={save}
      >
        <TextSizePicker />
        <ShortcutsToggle />
      </SettingsGroup>
      <SettingsGroup
        section="generale"
        group="Dati e backup"
        admin={admin}
        data={data}
        save={save}
      >
        <Backup admin={admin} />
      </SettingsGroup>
    </>
  )
}
