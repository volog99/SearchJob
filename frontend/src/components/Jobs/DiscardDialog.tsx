import { useState } from "react"

import type { JobStatusIn } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

type Reason = NonNullable<JobStatusIn["reason"]>
const REASONS: [Reason, string][] = [
  ["troppo lontano", "Troppo lontano"],
  ["stipendio", "Stipendio"],
  ["ruolo", "Ruolo"],
  ["azienda", "Azienda"],
  ["altro", "Altro"],
]

export default function DiscardDialog({
  onDiscard,
}: {
  onDiscard: (reason: Reason, note: string | null) => void
}) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState<Reason | null>(null)
  const [note, setNote] = useState("")
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" className="flex-1">
          Scarta
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Perché scarti questo annuncio?</DialogTitle>
        </DialogHeader>
        <p className="text-sm text-muted-foreground">
          Il motivo serve a proporti annunci più adatti.
        </p>
        <fieldset className="flex flex-col gap-2">
          {REASONS.map(([value, label]) => (
            <label key={value} className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name="motivo"
                value={value}
                checked={reason === value}
                onChange={() => setReason(value)}
              />
              {label}
            </label>
          ))}
        </fieldset>
        <div className="flex flex-col gap-1">
          <Label htmlFor="discard-note">Nota (facoltativa)</Label>
          <Input
            id="discard-note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
        <DialogFooter>
          <Button
            disabled={!reason}
            onClick={() => {
              if (!reason) return
              onDiscard(reason, note.trim() || null)
              setOpen(false)
            }}
          >
            Scarta annuncio
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
