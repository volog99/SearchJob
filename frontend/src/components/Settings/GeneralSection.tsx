import { useMutation } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { BackupService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { backupHint } from "@/components/Common/disabledReasons"
import FilePicker from "@/components/Common/FilePicker"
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
import { romeDay } from "@/lib/dates"
import { saveBlob } from "@/lib/download"
import { setShortcutsEnabled, shortcutsEnabled } from "@/lib/shortcuts"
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

export default function GeneralSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  return (
    <>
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
        <ShortcutsToggle />
        <SaveFromSite />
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
