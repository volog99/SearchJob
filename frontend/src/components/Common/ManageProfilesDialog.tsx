// Finestra «Gestisci profili»: elenco, rinomina in riga, eliminazione, nuovo profilo (spec 2026-11-10 §2).
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type Profile, ProfilesService } from "@/client"
import DeleteProfileDialog from "@/components/Common/DeleteProfileDialog"
import DisabledHint from "@/components/Common/DisabledHint"
import {
  deleteHint,
  nameError,
  profileLabel,
} from "@/components/Common/profileManage"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import { setActiveProfile } from "@/hooks/useActiveProfile"
import { errorText } from "@/lib/errorText"
import { PROFILES_KEY } from "@/lib/queryKeys"

function RenameRow({
  profile,
  profiles,
  onDone,
}: {
  profile: Profile
  profiles: Profile[]
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(profile.name ?? "")
  const [touched, setTouched] = useState(false)
  const problem = nameError(name, profiles, profile.id ?? undefined)
  const save = useMutation({
    mutationFn: () =>
      ProfilesService.updateProfile({
        path: { profile_id: profile.id ?? "" },
        body: { name: name.trim() },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      onDone()
    },
  })
  const submit = () => {
    setTouched(true)
    if (!problem && !save.isPending) save.mutate()
  }
  const inputId = `rinomina-${profile.id}`
  return (
    <div className="grid gap-1">
      <div className="flex flex-wrap items-center gap-2">
        <Input
          id={inputId}
          aria-label={`Nuovo nome per ${profileLabel(profile)}`}
          className="min-w-0 flex-1"
          autoFocus
          maxLength={120}
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault()
              submit()
            } else if (e.key === "Escape") {
              e.preventDefault()
              e.stopPropagation() // Esc annulla la rinomina, non chiude la finestra
              onDone()
            }
          }}
        />
        <LoadingButton size="sm" loading={save.isPending} onClick={submit}>
          Salva
        </LoadingButton>
        <Button size="sm" variant="outline" onClick={onDone}>
          Annulla
        </Button>
      </div>
      {(touched && problem) || save.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {touched && problem
            ? problem
            : errorText(save.error, "Rinomina non riuscita")}
        </p>
      ) : null}
    </div>
  )
}

function CreateForm({ profiles }: { profiles: Profile[] }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState("")
  const [touched, setTouched] = useState(false)
  const problem = nameError(name, profiles)
  const create = useMutation({
    mutationFn: () =>
      ProfilesService.createProfile({ body: { name: name.trim() } }),
    onSuccess: (res) => {
      if (res.data.id) setActiveProfile(res.data.id) // il nuovo profilo diventa attivo, come prima
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      setName("")
      setTouched(false)
    },
  })
  return (
    <form
      className="grid gap-2 border-t pt-4"
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (!problem && !create.isPending) create.mutate()
      }}
    >
      <Label htmlFor="nome-nuovo-profilo">Nome del nuovo profilo</Label>
      <div className="flex flex-wrap gap-2">
        <Input
          id="nome-nuovo-profilo"
          className="min-w-0 flex-1"
          maxLength={120}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <LoadingButton type="submit" loading={create.isPending}>
          Crea profilo
        </LoadingButton>
      </div>
      {(touched && problem) || create.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {touched && problem
            ? problem
            : errorText(create.error, "Creazione non riuscita")}
        </p>
      ) : null}
    </form>
  )
}

export default function ManageProfilesDialog({
  open,
  onOpenChange,
  profiles,
  activeId,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  profiles: Profile[]
  activeId: string | null | undefined
}) {
  const [renaming, setRenaming] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<Profile | null>(null)
  const onlyOne = deleteHint(profiles.length)
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="sm:max-w-lg"
        // Radix ascolta Esc sul documento prima del campo: durante la rinomina Esc annulla solo quella
        onEscapeKeyDown={(e) => renaming && e.preventDefault()}
      >
        <DialogHeader>
          <DialogTitle>Gestisci profili</DialogTitle>
          <DialogDescription>
            Rinomina o elimina i tuoi profili, oppure creane uno nuovo.
          </DialogDescription>
        </DialogHeader>
        <ul className="grid gap-3" aria-label="I tuoi profili">
          {profiles.map((p) => (
            <li key={p.id} className="grid min-w-0 gap-1">
              {renaming === p.id ? (
                <RenameRow
                  profile={p}
                  profiles={profiles}
                  onDone={() => setRenaming(null)}
                />
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="min-w-0 flex-1 basis-full break-words font-medium sm:basis-40">
                    {profileLabel(p)}
                  </span>
                  {p.id === activeId && (
                    <Badge variant="secondary">attivo</Badge>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setRenaming(p.id ?? null)}
                  >
                    Rinomina
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-destructive"
                    disabled={!!onlyOne}
                    aria-describedby={
                      onlyOne ? "perche-unico-profilo" : undefined
                    }
                    onClick={() => setDeleting(p)}
                  >
                    Elimina
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
        <DisabledHint id="perche-unico-profilo" reason={onlyOne} />
        <CreateForm profiles={profiles} />
      </DialogContent>
      {deleting?.id && (
        <DeleteProfileDialog
          profile={{ ...deleting, id: deleting.id }}
          profiles={profiles}
          activeId={activeId}
          onClose={() => setDeleting(null)}
        />
      )}
    </Dialog>
  )
}
