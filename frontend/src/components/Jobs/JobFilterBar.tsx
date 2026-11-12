// Barra dei filtri degli Annunci (spec otto funzioni §2.3): tutto nell'URL; «Salva ricerca» chiede un nome.
import { useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { activeFilters, type JobFilters } from "@/lib/jobFilters"

type Props = {
  filters: JobFilters
  sources: string[]
  onChange: (f: JobFilters) => void
  onSave: (name: string) => void
  saving?: boolean
}

const num = (v: string) => (Number(v) > 0 ? Number(v) : undefined)

function Field(p: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={p.id} className="text-xs text-muted-foreground">
        {p.label}
      </Label>
      {p.children}
    </div>
  )
}

export default function JobFilterBar(p: Props) {
  const f = p.filters
  const set = (patch: JobFilters) =>
    p.onChange(activeFilters({ ...f, ...patch }))
  const [naming, setNaming] = useState(false)
  const [name, setName] = useState("")
  const any = Object.keys(activeFilters(f)).length > 0
  return (
    <section
      aria-label="Filtri degli annunci"
      className="flex flex-wrap items-end gap-3 rounded-lg border bg-card p-3"
    >
      <Field id="filtro-testo" label="Cerca">
        <Input
          id="filtro-testo"
          className="w-48"
          value={f.q ?? ""}
          placeholder="ruolo, azienda, parola"
          onChange={(e) => set({ q: e.target.value })}
        />
      </Field>
      <Field id="filtro-luogo" label="Luogo">
        <Input
          id="filtro-luogo"
          className="w-36"
          value={f.luogo ?? ""}
          onChange={(e) => set({ luogo: e.target.value })}
        />
      </Field>
      <Field id="filtro-minuti" label="Tragitto max (min)">
        <Input
          id="filtro-minuti"
          type="number"
          min={0}
          className="w-24"
          value={f.minuti ?? ""}
          onChange={(e) => set({ minuti: num(e.target.value) })}
        />
      </Field>
      <Field id="filtro-ral" label="Stipendio min (€ l'anno)">
        <Input
          id="filtro-ral"
          type="number"
          min={0}
          step={1000}
          className="w-32"
          value={f.ral ?? ""}
          onChange={(e) => set({ ral: num(e.target.value) })}
        />
      </Field>
      <Field id="filtro-punteggio" label="Punteggio min">
        <Input
          id="filtro-punteggio"
          type="number"
          min={0}
          max={100}
          className="w-24"
          value={f.punteggio ?? ""}
          onChange={(e) => set({ punteggio: num(e.target.value) })}
        />
      </Field>
      <Field id="filtro-fonte" label="Fonte">
        <select
          id="filtro-fonte"
          className="h-9 rounded-md border bg-background px-2 text-sm"
          value={f.fonte ?? ""}
          onChange={(e) => set({ fonte: e.target.value || undefined })}
        >
          <option value="">Tutte</option>
          {p.sources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </Field>
      <div className="flex h-9 items-center gap-2">
        <Switch
          id="filtro-remoto"
          checked={Boolean(f.remoto)}
          onCheckedChange={(on) => set({ remoto: on || undefined })}
        />
        <Label htmlFor="filtro-remoto">Solo remoto</Label>
      </div>
      <div className="ml-auto flex gap-2">
        <Button
          variant="ghost"
          disabled={!any}
          onClick={() => p.onChange({ mansione: f.mansione, giorni: f.giorni })}
        >
          Azzera
        </Button>
        <Button variant="secondary" onClick={() => setNaming(true)}>
          Salva ricerca
        </Button>
      </div>
      <Dialog open={naming} onOpenChange={setNaming}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Salva ricerca</DialogTitle>
            <DialogDescription>
              Ritrovi questi filtri con un clic, con il numero di annunci nuovi
              dall'ultima volta.
            </DialogDescription>
          </DialogHeader>
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (!name.trim()) return
              p.onSave(name.trim())
              setName("")
              setNaming(false)
            }}
          >
            <div className="flex flex-col gap-1">
              <Label htmlFor="nome-ricerca">Nome</Label>
              <Input
                id="nome-ricerca"
                value={name}
                maxLength={80}
                autoFocus
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button type="submit" disabled={!name.trim() || p.saving}>
                Salva
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  )
}
