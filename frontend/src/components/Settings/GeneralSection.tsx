import { useMutation } from "@tanstack/react-query"
import { useRef, useState } from "react"

import { BackupService } from "@/client"
import DisabledHint from "@/components/Common/DisabledHint"
import { backupHint } from "@/components/Common/disabledReasons"
import { type Theme, useTheme } from "@/components/theme-provider"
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
import { SettingsGroup } from "./SettingsGroup"
import { errorReason, useAppSettings } from "./useAppSettings"

const THEMES: [Theme, string][] = [
  ["light", "Chiaro"],
  ["dark", "Scuro"],
  ["system", "Come il sistema"],
]

function ThemeChoice() {
  const { theme, setTheme } = useTheme()
  return (
    <div className="flex flex-col gap-1">
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Tema">
        {THEMES.map(([value, label]) => (
          <Button
            key={value}
            role="radio"
            aria-checked={theme === value}
            variant={theme === value ? "default" : "outline"}
            onClick={() => setTheme(value)}
          >
            {label}
          </Button>
        ))}
      </div>
      <span className="text-xs text-muted-foreground">
        Si applica subito, solo su questo browser.
      </span>
    </div>
  )
}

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
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      link.download = `searchjob-backup-${new Date().toISOString().slice(0, 10).replace(/-/g, "")}.sjbak`
      link.click()
      URL.revokeObjectURL(url)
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
        <Label htmlFor="backup-password">Master password</Label>
        <Input
          id="backup-password"
          type="password"
          className="w-60"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <span className="text-xs text-muted-foreground">
          La stessa della cassaforte: il file è cifrato con questa password.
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
        <Input
          type="file"
          accept=".sjbak"
          className="w-64"
          aria-label="File di backup"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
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
        <ThemeChoice />
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">Lingua</span>
          <span className="text-sm">Italiano</span>
          <span className="text-xs text-muted-foreground">
            Per ora l'app è solo in italiano.
          </span>
        </div>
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
